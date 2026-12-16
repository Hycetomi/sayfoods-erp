from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from core.models import Location, Notification, StaffProfile, User
from finance.models import GeneratedReport, OperatingExpense, PayrollRecord, StaffDeduction
from finance.services import (
    approve_and_pay_payroll,
    generate_monthly_payroll,
    generate_period_report,
)
from inventory.models import BaseMaterial, FinishedStock, ProductSKU
from sales.models import Customer, Order
from sales.services import create_and_confirm_order


class FinanceServiceTests(TestCase):
    def setUp(self):
        self.hq = Location.objects.create(name="HQ", code="HQ", can_repackage=True)
        self.admin = User.objects.create_user(
            username="admin_fin", password="pw", role=User.Role.ADMIN
        )
        self.manager = User.objects.create_user(
            username="mgr_fin", password="pw", role=User.Role.HQ_MANAGER
        )
        self.staff = StaffProfile.objects.create(
            location=self.hq,
            full_name="Amina Sorter",
            job_title="Egg Sorter",
            phone="08012345678",
            hire_date=date(2025, 1, 10),
            base_salary=Decimal("100000.00"),
        )

    def test_payroll_calculation_and_period_report_snapshot(self):
        today = timezone.localdate()
        month_start = today.replace(day=1)

        # Approved deduction (10,000) + unapproved deduction (5,000 -> ignored)
        StaffDeduction.objects.create(
            staff=self.staff,
            deduction_type=StaffDeduction.DeductionType.ABSENCE_FINE,
            amount=Decimal("10000.00"),
            deduction_date=today,
            payroll_month=month_start,
            reason="2 unexcused absences",
            is_approved=True,
            logged_by=self.manager,
            approved_by=self.admin,
        )
        StaffDeduction.objects.create(
            staff=self.staff,
            deduction_type=StaffDeduction.DeductionType.DAMAGE_DEDUCTION,
            amount=Decimal("5000.00"),
            deduction_date=today,
            payroll_month=month_start,
            reason="Pending review",
            is_approved=False,
            logged_by=self.manager,
        )

        records = generate_monthly_payroll(payroll_month=today, location=self.hq)
        self.assertEqual(len(records), 1)
        payroll = records[0]
        self.assertEqual(payroll.base_salary_snapshot, Decimal("100000.00"))
        self.assertEqual(payroll.total_deductions, Decimal("10000.00"))
        self.assertEqual(payroll.net_pay, Decimal("90000.00"))

        approve_and_pay_payroll(
            payroll_record_id=payroll.id,
            approved_by=self.admin,
            mark_paid=True,
        )
        payroll.refresh_from_db()
        self.assertEqual(payroll.status, PayrollRecord.Status.PAID)

        # Record a sale & an operating expense, then generate a frozen P&L report
        eggs = BaseMaterial.objects.create(
            name="Raw Eggs", code="EGG-F", base_unit=BaseMaterial.BaseUnit.PIECE
        )
        sku = ProductSKU.objects.create(
            name="Crate x30",
            sku_code="SKU-F30",
            base_material=eggs,
            base_units_per_sku=Decimal("30.0000"),
            retail_price=Decimal("6000.00"),
            wholesale_price=Decimal("5500.00"),
        )
        FinishedStock.objects.create(
            location=self.hq,
            product_sku=sku,
            quantity_on_hand=Decimal("50.0000"),
            weighted_avg_cogs=Decimal("4000.0000"),
        )
        customer = Customer.objects.create(name="Walk-in", customer_type=Customer.CustomerType.B2C)
        create_and_confirm_order(
            order_number="ORD-FIN-1",
            location=self.hq,
            customer=customer,
            channel=Order.Channel.B2C,
            items=[{"product_sku_id": sku.id, "quantity": Decimal("30")}],  # 180,000 rev, 120,000 COGS
            created_by=self.manager,
        )
        OperatingExpense.objects.create(
            location=self.hq,
            category=OperatingExpense.Category.FUEL_ENERGY,
            description="Generator diesel",
            amount=Decimal("15000.00"),
            expense_date=today,
            created_by=self.manager,
        )

        report = generate_period_report(
            period_type=GeneratedReport.PeriodType.MONTHLY,
            period_start=month_start,
            period_end=today,
            location=None,  # Consolidated
        )
        pnl = report.snapshot_data["pnl"]
        self.assertEqual(pnl["net_revenue"], "180000.00")
        self.assertEqual(pnl["cogs"], "120000.00")
        self.assertEqual(pnl["gross_profit"], "60000.00")
        self.assertEqual(pnl["operating_expenses"], "15000.00")
        self.assertEqual(pnl["payroll_expense"], "90000.00")
        self.assertEqual(pnl["net_profit"], "-45000.00")

        self.assertTrue(
            Notification.objects.filter(
                recipient=self.admin,
                notification_type=Notification.NotificationType.REPORT_READY,
                reference_id=report.id,
            ).exists()
        )
