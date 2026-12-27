"""Service functions for Payroll calculation, P&L aggregation, and Frozen Period-End Report Snapshots."""

from datetime import date, datetime, time
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from django.db import transaction
from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from core.models import Location, Notification, StaffProfile, User
from finance.models import (
    GeneratedReport,
    OperatingExpense,
    PayrollRecord,
    StaffDeduction,
    SupplierPayment,
)
from operations.models import BulkBatch, PackagingPurchase, ProcessingRun, StockTransfer, Supplier
from sales.models import CustomerPayment, CustomerReturn, Order, OrderItem

MONEY_QUANT = Decimal("0.01")


def _q_money(val: Decimal) -> Decimal:
    return val.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def _is_admin(user: User) -> bool:
    return bool(user.is_superuser or user.role == User.Role.ADMIN)


def _date_range_to_datetimes(period_start: date, period_end: date) -> tuple[datetime, datetime]:
    tz = timezone.get_current_timezone()
    start_dt = timezone.make_aware(datetime.combine(period_start, time.min), tz)
    end_dt = timezone.make_aware(datetime.combine(period_end, time.max), tz)
    return start_dt, end_dt


def get_supplier_payable_balance(supplier: Supplier) -> Decimal:
    """Compute Supplier Accounts Payable: External Bulk + Packaging Purchases - Paid Payouts."""
    bulk_billed = (
        BulkBatch.objects.filter(
            supplier=supplier,
            source_type=BulkBatch.SourceType.EXTERNAL_PURCHASE,
        ).aggregate(total=Sum("total_cost"))["total"]
        or Decimal("0.00")
    )
    packaging_billed = (
        PackagingPurchase.objects.filter(supplier=supplier).aggregate(total=Sum("total_cost"))[
            "total"
        ]
        or Decimal("0.00")
    )
    total_paid = (
        SupplierPayment.objects.filter(
            supplier=supplier,
            status=SupplierPayment.Status.PAID,
        ).aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    return _q_money(bulk_billed + packaging_billed - total_paid)


@transaction.atomic
def generate_monthly_payroll(
    *,
    payroll_month: date,
    location: Location | None = None,
) -> list[PayrollRecord]:
    """
    Compute monthly Net Pay = Base Salary - Approved Deductions for all active staff.
    Creates or updates DRAFT PayrollRecords (skips already APPROVED/PAID records).
    """
    month_start = payroll_month.replace(day=1)
    staff_qs = StaffProfile.objects.filter(
        employment_status=StaffProfile.EmploymentStatus.ACTIVE
    ).select_related("location")
    if location is not None:
        staff_qs = staff_qs.filter(location=location)

    records: list[PayrollRecord] = []
    for staff in staff_qs:
        existing = PayrollRecord.objects.select_for_update().filter(
            staff=staff, payroll_month=month_start
        ).first()
        if existing and existing.status in (
            PayrollRecord.Status.APPROVED,
            PayrollRecord.Status.PAID,
        ):
            records.append(existing)
            continue

        total_deductions = (
            StaffDeduction.objects.filter(
                staff=staff,
                payroll_month=month_start,
                is_approved=True,
            ).aggregate(total=Sum("amount"))["total"]
            or Decimal("0.00")
        )
        total_deductions = _q_money(total_deductions)
        net_pay = _q_money(staff.base_salary - total_deductions)

        if existing:
            existing.location = staff.location
            existing.base_salary_snapshot = staff.base_salary
            existing.total_deductions = total_deductions
            existing.net_pay = net_pay
            existing.status = PayrollRecord.Status.DRAFT
            existing.save(
                update_fields=[
                    "location",
                    "base_salary_snapshot",
                    "total_deductions",
                    "net_pay",
                    "status",
                    "updated_at",
                ]
            )
            records.append(existing)
        else:
            records.append(
                PayrollRecord.objects.create(
                    staff=staff,
                    location=staff.location,
                    payroll_month=month_start,
                    base_salary_snapshot=staff.base_salary,
                    total_deductions=total_deductions,
                    net_pay=net_pay,
                    status=PayrollRecord.Status.DRAFT,
                )
            )
    return records


@transaction.atomic
def approve_and_pay_payroll(
    *,
    payroll_record_id,
    approved_by: User,
    mark_paid: bool = False,
) -> PayrollRecord:
    """Admin-only payroll approval and payout confirmation."""
    if not _is_admin(approved_by):
        raise PermissionDenied("Only Admin users can approve or mark payroll as paid.")

    record = PayrollRecord.objects.select_for_update().get(id=payroll_record_id)
    if record.status == PayrollRecord.Status.VOIDED:
        raise ValidationError("Cannot approve or pay a voided payroll record.")

    record.approved_by = approved_by
    if mark_paid:
        record.status = PayrollRecord.Status.PAID
        record.paid_at = timezone.now()
    else:
        record.status = PayrollRecord.Status.APPROVED

    record.save(update_fields=["approved_by", "status", "paid_at", "updated_at"])
    return record


def compute_pnl_and_report_snapshot(
    *,
    period_start: date,
    period_end: date,
    location: Location | None = None,
) -> dict[str, Any]:
    """
    Compute Branch-level or Consolidated P&L, Cash Flow, Top SKUs, and Farm Scorecard.
    Inter-branch transfers are moved at cost and never counted as revenue or profit.
    """
    if period_end < period_start:
        raise ValidationError("period_end cannot be before period_start.")

    start_dt, end_dt = _date_range_to_datetimes(period_start, period_end)

    orders_qs = Order.objects.filter(
        status=Order.Status.CONFIRMED,
        created_at__range=(start_dt, end_dt),
    )
    returns_qs = CustomerReturn.objects.filter(
        order__status=Order.Status.CONFIRMED,
        created_at__range=(start_dt, end_dt),
    )
    runs_qs = ProcessingRun.objects.filter(
        status=ProcessingRun.Status.COMPLETED,
        created_at__range=(start_dt, end_dt),
    )
    transfers_qs = StockTransfer.objects.filter(
        status=StockTransfer.Status.RECEIVED,
        received_at__range=(start_dt, end_dt),
    )
    expenses_qs = OperatingExpense.objects.filter(
        status=OperatingExpense.Status.RECORDED,
        expense_date__range=(period_start, period_end),
    )
    payroll_qs = PayrollRecord.objects.filter(
        status=PayrollRecord.Status.PAID,
        paid_at__range=(start_dt, end_dt),
    )
    customer_payments_qs = CustomerPayment.objects.filter(
        status=CustomerPayment.Status.CONFIRMED,
        verified_at__range=(start_dt, end_dt),
    )
    supplier_payments_qs = SupplierPayment.objects.filter(
        status=SupplierPayment.Status.PAID,
        created_at__range=(start_dt, end_dt),
    )
    batches_qs = BulkBatch.objects.filter(
        source_type=BulkBatch.SourceType.EXTERNAL_PURCHASE,
        received_at__range=(start_dt, end_dt),
    )

    if location is not None:
        orders_qs = orders_qs.filter(location=location)
        returns_qs = returns_qs.filter(order__location=location)
        runs_qs = runs_qs.filter(location=location)
        transfers_qs = transfers_qs.filter(to_location=location)
        expenses_qs = expenses_qs.filter(location=location)
        payroll_qs = payroll_qs.filter(location=location)
        customer_payments_qs = customer_payments_qs.filter(location=location)
        supplier_payments_qs = supplier_payments_qs.filter(location=location)
        batches_qs = batches_qs.filter(location=location)

    gross_sales = orders_qs.aggregate(total=Sum("total_amount"))["total"] or Decimal("0.00")
    credit_notes_refunds = (
        returns_qs.filter(
            resolution__in=[
                CustomerReturn.Resolution.CREDIT_NOTE,
                CustomerReturn.Resolution.REFUND,
            ]
        ).aggregate(total=Sum("credit_amount"))["total"]
        or Decimal("0.00")
    )
    net_revenue = _q_money(gross_sales - credit_notes_refunds)

    order_items_cogs = (
        OrderItem.objects.filter(order__in=orders_qs)
        .annotate(
            item_cogs=ExpressionWrapper(
                F("quantity") * F("unit_cogs_snapshot"),
                output_field=DecimalField(max_digits=18, decimal_places=4),
            )
        )
        .aggregate(total=Sum("item_cogs"))["total"]
        or Decimal("0.00")
    )
    replacement_cogs = returns_qs.filter(
        resolution=CustomerReturn.Resolution.REPLACEMENT
    ).aggregate(total=Sum("replacement_cogs"))["total"] or Decimal("0.00")
    total_cogs = _q_money(order_items_cogs + replacement_cogs)

    processing_spoilage = runs_qs.aggregate(total=Sum("spoilage_cost"))["total"] or Decimal("0.00")
    transit_spoilage = (
        transfers_qs.annotate(
            loss=ExpressionWrapper(
                F("quantity_spoilage") * F("unit_cost_snapshot"),
                output_field=DecimalField(max_digits=18, decimal_places=4),
            )
        ).aggregate(total=Sum("loss"))["total"]
        or Decimal("0.00")
    )
    total_spoilage = _q_money(processing_spoilage + transit_spoilage)

    gross_profit = _q_money(net_revenue - total_cogs - total_spoilage)
    operating_expenses = _q_money(expenses_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00"))

    # P&L payroll expense = Gross salary - Fines/Damages (Salary advances are cash timing, not expense reduction)
    advances_deducted_qs = StaffDeduction.objects.filter(
        deduction_type=StaffDeduction.DeductionType.SALARY_ADVANCE,
        is_approved=True,
        payroll_month__in=payroll_qs.values_list("payroll_month", flat=True),
        staff__in=payroll_qs.values_list("staff", flat=True),
    )
    advances_deducted_on_paid = _q_money(
        advances_deducted_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    )
    payroll_net_paid = _q_money(payroll_qs.aggregate(total=Sum("net_pay"))["total"] or Decimal("0.00"))
    payroll_expense = _q_money(payroll_net_paid + advances_deducted_on_paid)
    net_profit = _q_money(gross_profit - operating_expenses - payroll_expense)

    # Cash flow tracks actual cash disbursed: salary advances on deduction_date + net pay on paid_at
    advances_disbursed_qs = StaffDeduction.objects.filter(
        deduction_type=StaffDeduction.DeductionType.SALARY_ADVANCE,
        is_approved=True,
        deduction_date__range=(period_start, period_end),
    )
    if location is not None:
        advances_disbursed_qs = advances_disbursed_qs.filter(staff__location=location)
    salary_advances_disbursed = _q_money(
        advances_disbursed_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    )

    customer_collections = _q_money(
        customer_payments_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    )
    # Cash handed back on refunds is a real outflow, whatever later happened to the order
    refund_payouts_qs = CustomerReturn.objects.filter(
        refund_paid_out__gt=Decimal("0.00"),
        created_at__range=(start_dt, end_dt),
    )
    if location is not None:
        refund_payouts_qs = refund_payouts_qs.filter(order__location=location)
    refunds_paid_out = _q_money(
        refund_payouts_qs.aggregate(total=Sum("refund_paid_out"))["total"] or Decimal("0.00")
    )
    supplier_payouts = _q_money(
        supplier_payments_qs.aggregate(total=Sum("amount"))["total"] or Decimal("0.00")
    )
    net_cash_flow = _q_money(
        customer_collections
        - refunds_paid_out
        - supplier_payouts
        - operating_expenses
        - payroll_net_paid
        - salary_advances_disbursed
    )

    top_skus_raw = (
        OrderItem.objects.filter(order__in=orders_qs)
        .values("product_sku__sku_code", "product_sku__name")
        .annotate(
            units_sold=Sum("quantity"),
            revenue=Sum("line_total"),
        )
        .order_by("-revenue")[:10]
    )
    top_skus = [
        {
            "sku_code": row["product_sku__sku_code"],
            "name": row["product_sku__name"],
            "units_sold": str(row["units_sold"]),
            "revenue": str(_q_money(row["revenue"])),
        }
        for row in top_skus_raw
    ]

    farm_scorecard_raw = (
        batches_qs.filter(supplier__isnull=False)
        .values("supplier__id", "supplier__name")
        .annotate(
            total_quantity=Sum("initial_quantity"),
            total_cost=Sum("total_cost"),
        )
        .order_by("-total_cost")
    )
    farm_scorecard = [
        {
            "supplier_id": str(row["supplier__id"]),
            "supplier_name": row["supplier__name"],
            "total_quantity": str(row["total_quantity"]),
            "total_cost": str(_q_money(row["total_cost"])),
            "avg_unit_cost": str(
                (row["total_cost"] / row["total_quantity"]).quantize(
                    Decimal("0.0001"), rounding=ROUND_HALF_UP
                )
                if row["total_quantity"]
                else Decimal("0.0000")
            ),
        }
        for row in farm_scorecard_raw
    ]

    return {
        "scope": location.code if location else "CONSOLIDATED",
        "period_start": period_start.isoformat(),
        "period_end": period_end.isoformat(),
        "pnl": {
            "gross_sales": str(_q_money(gross_sales)),
            "credit_notes_refunds": str(_q_money(credit_notes_refunds)),
            "net_revenue": str(net_revenue),
            "cogs": str(total_cogs),
            "spoilage_writeoff": str(total_spoilage),
            "gross_profit": str(gross_profit),
            "operating_expenses": str(operating_expenses),
            "payroll_expense": str(payroll_expense),
            "net_profit": str(net_profit),
        },
        "cash_flow": {
            "customer_collections": str(customer_collections),
            "refunds_paid_out": str(refunds_paid_out),
            "supplier_payouts": str(supplier_payouts),
            "operating_expenses": str(operating_expenses),
            "payroll_paid": str(payroll_net_paid),
            "salary_advances_disbursed": str(salary_advances_disbursed),
            "net_cash_flow": str(net_cash_flow),
        },
        "top_skus": top_skus,
        "farm_scorecard": farm_scorecard,
    }


@transaction.atomic
def generate_period_report(
    *,
    period_type: str,
    period_start: date,
    period_end: date,
    location: Location | None = None,
) -> GeneratedReport:
    """Compile and freeze a period-end GeneratedReport snapshot and notify Admin users."""
    snapshot = compute_pnl_and_report_snapshot(
        period_start=period_start,
        period_end=period_end,
        location=location,
    )
    report = GeneratedReport.objects.create(
        period_type=period_type,
        period_start=period_start,
        period_end=period_end,
        location=location,
        snapshot_data=snapshot,
    )

    scope_label = location.name if location else "Consolidated"
    admins = list(User.objects.filter(role=User.Role.ADMIN, is_active=True))
    for admin_user in admins:
        Notification.objects.create(
            recipient=admin_user,
            notification_type=Notification.NotificationType.REPORT_READY,
            title=f"{report.get_period_type_display()} Report Ready ({scope_label})",
            message=(
                f"Frozen {report.get_period_type_display().lower()} report for "
                f"{period_start} to {period_end} ({scope_label}) is ready for review."
            ),
            reference_id=report.id,
        )

    return report
