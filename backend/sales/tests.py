from decimal import Decimal

from django.test import TestCase
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.test import APIClient

from core.models import Location, Notification, User
from inventory.models import BaseMaterial, BranchSKUConfig, FinishedStock, ProductSKU
from sales.models import Customer, CustomerPayment, CustomerReturn, Order
from sales.services import (
    create_and_confirm_order,
    get_customer_ledger,
    get_customer_outstanding_balance,
    log_customer_payment,
    record_customer_return,
    verify_customer_payment,
    void_order,
)


class SalesServiceTests(TestCase):
    def setUp(self):
        self.hq = Location.objects.create(name="HQ", code="HQ", can_repackage=True)
        self.branch2 = Location.objects.create(name="Branch 2", code="BR2", can_repackage=False)

        self.admin = User.objects.create_user(
            username="admin_sales", password="pw", role=User.Role.ADMIN
        )
        self.rep = User.objects.create_user(
            username="rep_br2",
            password="pw",
            role=User.Role.BRANCH_SALES_REP,
            assigned_location=self.branch2,
        )

        self.eggs = BaseMaterial.objects.create(
            name="Raw Eggs", code="EGG-S", base_unit=BaseMaterial.BaseUnit.PIECE
        )
        self.sku = ProductSKU.objects.create(
            name="Crate x30 Eggs",
            sku_code="SKU-X30",
            base_material=self.eggs,
            base_units_per_sku=Decimal("30.0000"),
            retail_price=Decimal("5500.00"),
            wholesale_price=Decimal("5000.00"),
            allow_b2b=True,
            allow_b2c=True,
        )
        BranchSKUConfig.objects.create(location=self.branch2, product_sku=self.sku, is_enabled=True)
        FinishedStock.objects.create(
            location=self.branch2,
            product_sku=self.sku,
            quantity_on_hand=Decimal("100.0000"),
            weighted_avg_cogs=Decimal("4000.0000"),
        )

        self.b2b_client = Customer.objects.create(
            name="SuperMart Ltd",
            customer_type=Customer.CustomerType.B2B,
            payment_terms=Customer.PaymentTerms.BI_WEEKLY,
            credit_limit=Decimal("30000.00"),
            assigned_location=self.branch2,
        )

    def test_order_credit_limit_anti_theft_payment_and_auto_fifo(self):
        # Order 1: 4 crates @ 5000 = 20,000
        order1 = create_and_confirm_order(
            order_number="ORD-001",
            location=self.branch2,
            customer=self.b2b_client,
            channel=Order.Channel.B2B,
            items=[{"product_sku_id": self.sku.id, "quantity": Decimal("4")}],
            created_by=self.rep,
        )
        self.assertEqual(order1.total_amount, Decimal("20000.00"))
        self.assertEqual(get_customer_outstanding_balance(self.b2b_client), Decimal("20000.00"))

        # Order 2: 3 crates @ 5000 = 15,000 -> total 35,000 > 30,000 credit limit -> blocked for Rep
        with self.assertRaises(PermissionDenied):
            create_and_confirm_order(
                order_number="ORD-002",
                location=self.branch2,
                customer=self.b2b_client,
                channel=Order.Channel.B2B,
                items=[{"product_sku_id": self.sku.id, "quantity": Decimal("3")}],
                created_by=self.rep,
            )

        # Admin override allows Order 2
        order2 = create_and_confirm_order(
            order_number="ORD-002",
            location=self.branch2,
            customer=self.b2b_client,
            channel=Order.Channel.B2B,
            items=[{"product_sku_id": self.sku.id, "quantity": Decimal("3")}],
            created_by=self.rep,
            override_credit_limit=True,
            credit_override_by=self.admin,
        )
        self.assertTrue(order2.credit_limit_overridden)

        # Rep cannot log Cash payment
        with self.assertRaises(PermissionDenied):
            log_customer_payment(
                customer=self.b2b_client,
                location=self.branch2,
                amount=Decimal("25000.00"),
                payment_method=CustomerPayment.PaymentMethod.CASH,
                logged_by=self.rep,
            )

        # Rep logs Bank Transfer of 40,000 (overpays total 35,000 by 5,000)
        payment = log_customer_payment(
            customer=self.b2b_client,
            location=self.branch2,
            amount=Decimal("40000.00"),
            payment_method=CustomerPayment.PaymentMethod.BANK_TRANSFER,
            bank_reference="GTB-998877",
            sender_name="SuperMart Ltd",
            receipt_url="https://r2.sayfoods.local/receipt1.png",
            logged_by=self.rep,
        )
        self.assertEqual(payment.status, CustomerPayment.Status.PENDING)
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.admin,
                notification_type=Notification.NotificationType.PENDING_TRANSFER,
                reference_id=payment.id,
            ).exists()
        )

        # Admin confirms -> Auto-FIFO settles Order 1 (20,000), Order 2 (15,000), leaves 5,000 unallocated_credit
        payment = verify_customer_payment(
            payment_id=payment.id,
            action="CONFIRM",
            verified_by=self.admin,
        )
        order1.refresh_from_db()
        order2.refresh_from_db()
        self.assertEqual(order1.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(order2.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(payment.unallocated_credit, Decimal("5000.00"))
        self.assertEqual(get_customer_outstanding_balance(self.b2b_client), Decimal("-5000.00"))

        # Order 3 (1 crate = 5,000) auto-applies the 5,000 unallocated_credit and is immediately PAID!
        order3 = create_and_confirm_order(
            order_number="ORD-003",
            location=self.branch2,
            customer=self.b2b_client,
            channel=Order.Channel.B2B,
            items=[{"product_sku_id": self.sku.id, "quantity": Decimal("1")}],
            created_by=self.rep,
        )
        payment.refresh_from_db()
        self.assertEqual(order3.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(payment.unallocated_credit, Decimal("0.00"))

    def test_void_order_and_customer_returns(self):
        order = create_and_confirm_order(
            order_number="ORD-RET",
            location=self.branch2,
            customer=self.b2b_client,
            channel=Order.Channel.B2B,
            items=[{"product_sku_id": self.sku.id, "quantity": Decimal("5")}],
            created_by=self.rep,
        )
        stock = FinishedStock.objects.get(location=self.branch2, product_sku=self.sku)
        self.assertEqual(stock.quantity_on_hand, Decimal("95.0000"))

        # Replacement return: deducts 1 replacement crate, logs replacement_cogs = 4000, ledger unchanged (25,000)
        ret = record_customer_return(
            order_id=order.id,
            product_sku=self.sku,
            quantity=Decimal("1"),
            reason="Cracked eggs on delivery",
            created_by=self.rep,
            resolution=CustomerReturn.Resolution.REPLACEMENT,
            stock_disposition=CustomerReturn.StockDisposition.SPOILAGE,
        )
        stock.refresh_from_db()
        self.assertEqual(stock.quantity_on_hand, Decimal("94.0000"))
        self.assertEqual(ret.replacement_cogs, Decimal("4000.00"))
        self.assertEqual(get_customer_outstanding_balance(self.b2b_client), Decimal("25000.00"))

        # Voiding order restores the 5 original crates (94 + 5 = 99) and zeroes customer balance
        void_order(order_id=order.id, voided_by=self.admin, void_reason="Duplicate invoice")
        stock.refresh_from_db()
        self.assertEqual(stock.quantity_on_hand, Decimal("99.0000"))
        self.assertEqual(get_customer_outstanding_balance(self.b2b_client), Decimal("0.00"))

    # --- helpers for the fixes below ---------------------------------------------------------

    def _order(self, number, qty, created_by=None, location=None):
        return create_and_confirm_order(
            order_number=number,
            location=location or self.branch2,
            customer=self.b2b_client,
            channel=Order.Channel.B2B,
            items=[{"product_sku_id": self.sku.id, "quantity": Decimal(qty)}],
            created_by=created_by or self.rep,
        )

    def _pay_and_confirm(self, amount):
        payment = log_customer_payment(
            customer=self.b2b_client,
            location=self.branch2,
            amount=Decimal(amount),
            payment_method=CustomerPayment.PaymentMethod.CASH,
            logged_by=self.admin,
        )
        return verify_customer_payment(payment_id=payment.id, action="CONFIRM", verified_by=self.admin)

    def test_rep_cannot_log_return_on_another_branch_order(self):
        FinishedStock.objects.create(
            location=self.hq,
            product_sku=self.sku,
            quantity_on_hand=Decimal("10.0000"),
            weighted_avg_cogs=Decimal("4000.0000"),
        )
        hq_order = self._order("ORD-HQ-1", "1", created_by=self.admin, location=self.hq)
        with self.assertRaises(PermissionDenied):
            record_customer_return(
                order_id=hq_order.id,
                product_sku=self.sku,
                quantity=Decimal("1"),
                reason="Cross-branch credit attempt",
                created_by=self.rep,
                resolution=CustomerReturn.Resolution.CREDIT_NOTE,
            )
        self.assertFalse(CustomerReturn.objects.filter(order=hq_order).exists())

    def test_void_after_restock_return_does_not_double_count_stock(self):
        order = self._order("ORD-VOID-RS", "5")
        stock = FinishedStock.objects.get(location=self.branch2, product_sku=self.sku)
        self.assertEqual(stock.quantity_on_hand, Decimal("95.0000"))

        # 2 crates come back and are restocked -> 97
        record_customer_return(
            order_id=order.id,
            product_sku=self.sku,
            quantity=Decimal("2"),
            reason="Customer over-ordered",
            created_by=self.rep,
            resolution=CustomerReturn.Resolution.CREDIT_NOTE,
            stock_disposition=CustomerReturn.StockDisposition.RESTOCK,
        )
        stock.refresh_from_db()
        self.assertEqual(stock.quantity_on_hand, Decimal("97.0000"))

        # Void brings back only the 3 crates still with the customer -> 100, not 102
        void_order(order_id=order.id, voided_by=self.admin, void_reason="Order cancelled")
        stock.refresh_from_db()
        self.assertEqual(stock.quantity_on_hand, Decimal("100.0000"))

    def test_credit_note_on_paid_order_becomes_usable_customer_credit(self):
        order = self._order("ORD-CN-PAID", "1")  # 5,000
        payment = self._pay_and_confirm("5000.00")
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)

        record_customer_return(
            order_id=order.id,
            product_sku=self.sku,
            quantity=Decimal("1"),
            reason="Whole crate cracked",
            created_by=self.rep,
            resolution=CustomerReturn.Resolution.CREDIT_NOTE,
        )
        payment.refresh_from_db()
        order.refresh_from_db()
        self.assertEqual(order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(payment.unallocated_credit, Decimal("5000.00"))
        self.assertEqual(get_customer_outstanding_balance(self.b2b_client), Decimal("-5000.00"))

        # The next order is settled by that credit, and ledger + order status agree
        next_order = self._order("ORD-CN-NEXT", "1")
        self.assertEqual(next_order.payment_status, Order.PaymentStatus.PAID)
        self.assertEqual(get_customer_outstanding_balance(self.b2b_client), Decimal("0.00"))

    def test_refund_on_paid_order_records_cash_payout_not_credit(self):
        order = self._order("ORD-RF-PAID", "1")  # 5,000
        payment = self._pay_and_confirm("5000.00")

        ret = record_customer_return(
            order_id=order.id,
            product_sku=self.sku,
            quantity=Decimal("1"),
            reason="Refunded in cash",
            created_by=self.admin,
            resolution=CustomerReturn.Resolution.REFUND,
        )
        payment.refresh_from_db()
        self.assertEqual(ret.refund_paid_out, Decimal("5000.00"))
        self.assertEqual(payment.unallocated_credit, Decimal("0.00"))  # no double benefit
        self.assertEqual(get_customer_outstanding_balance(self.b2b_client), Decimal("0.00"))
        ledger = get_customer_ledger(self.b2b_client)
        self.assertIn("REFUND_PAYOUT", [e["entry_type"] for e in ledger["entries"]])
        self.assertEqual(ledger["outstanding_balance"], "0.00")

        # A new order is NOT paid by the refunded money
        next_order = self._order("ORD-RF-NEXT", "1")
        self.assertEqual(next_order.payment_status, Order.PaymentStatus.UNPAID)
        self.assertEqual(get_customer_outstanding_balance(self.b2b_client), Decimal("5000.00"))

        # Voiding the refunded order keeps the cash payout on the books
        void_order(order_id=order.id, voided_by=self.admin, void_reason="Cancelled after refund")
        self.assertEqual(get_customer_outstanding_balance(self.b2b_client), Decimal("5000.00"))

    def test_list_endpoints_accept_page_size(self):
        for i in range(3):
            Customer.objects.create(name=f"Extra Customer {i}")
        client = APIClient()
        client.force_authenticate(user=self.admin)
        res = client.get("/api/sales/customers/?page_size=2")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data["results"]), 2)
        self.assertEqual(res.data["count"], 4)
        capped = client.get("/api/sales/customers/?page_size=100000")
        self.assertEqual(len(capped.data["results"]), 4)  # max_page_size caps, never errors
