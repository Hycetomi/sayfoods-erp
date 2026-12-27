from decimal import Decimal

from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.tokens import AccessToken

from core.models import Location, User
from inventory.models import (
    BaseMaterial,
    BranchSKUConfig,
    FinishedStock,
    PackagingMaterial,
    ProductSKU,
)
from operations.models import Supplier
from operations.services import record_packaging_purchase
from sales.models import Customer, CustomerPayment, PaymentAllocation


class APIRBACIntegrationTests(APITestCase):
    def setUp(self):
        self.hq = Location.objects.create(name="HQ", code="HQ", can_repackage=True)
        self.br2 = Location.objects.create(name="Branch 2", code="BR2", can_repackage=False)

        self.admin = User.objects.create_user(
            username="api_admin", password="Password123!", role=User.Role.ADMIN
        )
        self.rep = User.objects.create_user(
            username="api_rep",
            password="Password123!",
            role=User.Role.BRANCH_SALES_REP,
            assigned_location=self.br2,
        )

        self.eggs = BaseMaterial.objects.create(
            name="Raw Eggs", code="EGG-API", base_unit=BaseMaterial.BaseUnit.PIECE
        )
        self.sku_enabled = ProductSKU.objects.create(
            name="Open Crate x30",
            sku_code="SKU-API-30",
            base_material=self.eggs,
            base_units_per_sku=Decimal("30.0000"),
            retail_price=Decimal("5500.00"),
            wholesale_price=Decimal("5000.00"),
        )
        self.sku_hq_only = ProductSKU.objects.create(
            name="HQ Master Carton",
            sku_code="SKU-API-HQ",
            base_material=self.eggs,
            base_units_per_sku=Decimal("288.0000"),
            retail_price=Decimal("45000.00"),
            wholesale_price=Decimal("42000.00"),
        )
        BranchSKUConfig.objects.create(
            location=self.br2, product_sku=self.sku_enabled, is_enabled=True
        )
        FinishedStock.objects.create(
            location=self.br2,
            product_sku=self.sku_enabled,
            quantity_on_hand=Decimal("20.0000"),
            weighted_avg_cogs=Decimal("4100.0000"),
        )
        FinishedStock.objects.create(
            location=self.hq,
            product_sku=self.sku_hq_only,
            quantity_on_hand=Decimal("10.0000"),
            weighted_avg_cogs=Decimal("35000.0000"),
        )
        self.customer = Customer.objects.create(
            name="Branch 2 Retail Client",
            customer_type=Customer.CustomerType.B2C,
            assigned_location=self.br2,
        )

    def test_jwt_claims_and_branch_rep_isolation(self):
        # 1. Login as Branch Sales Rep & verify custom JWT claims
        res = self.client.post(
            "/api/auth/token/",
            {"username": "api_rep", "password": "Password123!"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        token = AccessToken(res.data["access"])
        self.assertEqual(token["role"], User.Role.BRANCH_SALES_REP)
        self.assertEqual(token["assigned_location_code"], "BR2")

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")

        # 2. Rep only sees branch-enabled SKU
        skus_res = self.client.get("/api/inventory/skus/")
        self.assertEqual(skus_res.status_code, status.HTTP_200_OK)
        sku_codes = [item["sku_code"] for item in skus_res.data["results"]]
        self.assertEqual(sku_codes, ["SKU-API-30"])

        # 3. Rep only sees own-branch FinishedStock and COGS is hidden
        stock_res = self.client.get("/api/inventory/finished-stock/")
        self.assertEqual(stock_res.status_code, status.HTTP_200_OK)
        self.assertEqual(len(stock_res.data["results"]), 1)
        self.assertNotIn("weighted_avg_cogs", stock_res.data["results"][0])

        # 4. Rep is blocked from Finance reports, Payroll, and Processing Runs
        self.assertEqual(self.client.get("/api/finance/reports/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(self.client.get("/api/finance/payroll/").status_code, status.HTTP_403_FORBIDDEN)
        self.assertEqual(
            self.client.get("/api/operations/processing-runs/").status_code,
            status.HTTP_403_FORBIDDEN,
        )

    def test_end_to_end_order_payment_and_admin_fifo_verification(self):
        # Rep creates order
        self.client.force_authenticate(user=self.rep)
        order_res = self.client.post(
            "/api/sales/orders/",
            {
                "order_number": "ORD-API-001",
                "location": str(self.br2.id),
                "customer": str(self.customer.id),
                "channel": "B2C",
                "items": [{"product_sku_id": str(self.sku_enabled.id), "quantity": "2"}],
            },
            format="json",
        )
        self.assertEqual(order_res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(order_res.data["total_amount"], "11000.00")
        self.assertNotIn("unit_cogs_snapshot", order_res.data["items"][0])
        order_id = order_res.data["id"]

        # Rep logs Bank Transfer payment
        pay_res = self.client.post(
            "/api/sales/payments/",
            {
                "customer": str(self.customer.id),
                "location": str(self.br2.id),
                "amount": "11000.00",
                "payment_method": "BANK_TRANSFER",
                "bank_reference": "ACCESS-12345",
                "sender_name": "Branch 2 Retail Client",
                "receipt_url": "https://r2.sayfoods.local/r1.png",
            },
            format="json",
        )
        self.assertEqual(pay_res.status_code, status.HTTP_201_CREATED)
        payment_id = pay_res.data["id"]

        # Rep cannot verify own payment
        rep_verify = self.client.post(
            f"/api/sales/payments/{payment_id}/verify/",
            {"action": "CONFIRM"},
            format="json",
        )
        self.assertEqual(rep_verify.status_code, status.HTTP_403_FORBIDDEN)

        # Admin verifies payment -> Auto-FIFO marks order PAID
        self.client.force_authenticate(user=self.admin)
        admin_verify = self.client.post(
            f"/api/sales/payments/{payment_id}/verify/",
            {"action": "CONFIRM"},
            format="json",
        )
        self.assertEqual(admin_verify.status_code, status.HTTP_200_OK)
        self.assertEqual(admin_verify.data["status"], "CONFIRMED")

        order_check = self.client.get(f"/api/sales/orders/{order_id}/")
        self.assertEqual(order_check.data["payment_status"], "PAID")
        self.assertIn("unit_cogs_snapshot", order_check.data["items"][0])

        # Verify Customer Profile Running Ledger endpoint
        ledger_res = self.client.get(f"/api/sales/customers/{self.customer.id}/ledger/")
        self.assertEqual(ledger_res.status_code, status.HTTP_200_OK)
        self.assertEqual(ledger_res.data["total_invoiced"], "11000.00")
        self.assertEqual(ledger_res.data["total_credited"], "11000.00")
        self.assertEqual(ledger_res.data["outstanding_balance"], "0.00")
        self.assertEqual(len(ledger_res.data["entries"]), 2)

        # Admin reverses confirmed payment -> allocations soft-reversed, order returns to UNPAID
        rev_res = self.client.post(
            f"/api/sales/payments/{payment_id}/reverse/",
            {"reversal_reason": "Bank transfer bounced"},
            format="json",
        )
        self.assertEqual(rev_res.status_code, status.HTTP_200_OK)
        self.assertEqual(rev_res.data["status"], CustomerPayment.Status.REVERSED)
        self.assertTrue(
            PaymentAllocation.objects.filter(payment_id=payment_id, is_reversed=True).exists()
        )
        order_after_rev = self.client.get(f"/api/sales/orders/{order_id}/")
        self.assertEqual(order_after_rev.data["payment_status"], "UNPAID")

    def test_security_controls_and_accounting_hardening(self):
        # 1. Rep cannot raise customer credit_limit or change payment_terms
        self.client.force_authenticate(user=self.rep)
        patch_res = self.client.patch(
            f"/api/sales/customers/{self.customer.id}/",
            {"credit_limit": "999999.00"},
            format="json",
        )
        self.assertEqual(patch_res.status_code, status.HTTP_400_BAD_REQUEST)

        # 2. Rep cannot override catalog unit_price on order
        price_res = self.client.post(
            "/api/sales/orders/",
            {
                "order_number": "ORD-TAMPER-1",
                "location": str(self.br2.id),
                "customer": str(self.customer.id),
                "channel": "B2C",
                "items": [
                    {
                        "product_sku_id": str(self.sku_enabled.id),
                        "quantity": "1",
                        "unit_price": "1.00",
                    }
                ],
            },
            format="json",
        )
        self.assertEqual(price_res.status_code, status.HTTP_403_FORBIDDEN)

        # 3. Duplicate order_number returns 400 (not 500)
        ok_order = self.client.post(
            "/api/sales/orders/",
            {
                "order_number": "ORD-DUP-1",
                "location": str(self.br2.id),
                "customer": str(self.customer.id),
                "channel": "B2C",
                "items": [{"product_sku_id": str(self.sku_enabled.id), "quantity": "2"}],
            },
            format="json",
        )
        self.assertEqual(ok_order.status_code, status.HTTP_201_CREATED)
        dup_order = self.client.post(
            "/api/sales/orders/",
            {
                "order_number": "ORD-DUP-1",
                "location": str(self.br2.id),
                "customer": str(self.customer.id),
                "channel": "B2C",
                "items": [{"product_sku_id": str(self.sku_enabled.id), "quantity": "1"}],
            },
            format="json",
        )
        self.assertEqual(dup_order.status_code, status.HTTP_400_BAD_REQUEST)

        # 4. Capped return & credit note synced to order status
        order_id = ok_order.data["id"]
        over_ret = self.client.post(
            "/api/sales/returns/",
            {
                "order": order_id,
                "product_sku": str(self.sku_enabled.id),
                "quantity": "5",
                "resolution": "CREDIT_NOTE",
                "stock_disposition": "SPOILAGE",
                "reason": "Too many returned",
            },
            format="json",
        )
        self.assertEqual(over_ret.status_code, status.HTTP_400_BAD_REQUEST)

        valid_ret = self.client.post(
            "/api/sales/returns/",
            {
                "order": order_id,
                "product_sku": str(self.sku_enabled.id),
                "quantity": "2",
                "resolution": "CREDIT_NOTE",
                "stock_disposition": "SPOILAGE",
                "reason": "Damaged in transit",
            },
            format="json",
        )
        self.assertEqual(valid_ret.status_code, status.HTTP_201_CREATED)
        order_check = self.client.get(f"/api/sales/orders/{order_id}/")
        self.assertEqual(order_check.data["payment_status"], "PAID")

        # 5. Packaging purchase updates weighted avg cost & Supplier AP
        self.client.force_authenticate(user=self.admin)
        supplier = Supplier.objects.create(
            name="PackCo", supplier_type=Supplier.SupplierType.PACKAGING
        )
        pkg = PackagingMaterial.objects.create(
            name="Box",
            sku_code="PKG-TEST-BOX",
            location=self.hq,
            quantity_on_hand=Decimal("10.0000"),
            weighted_avg_cost=Decimal("100.0000"),
        )
        record_packaging_purchase(
            purchase_code="PKG-PO-1",
            location=self.hq,
            packaging_material=pkg,
            supplier=supplier,
            quantity=Decimal("10"),
            total_cost=Decimal("2000.00"),
            created_by=self.admin,
        )
        pkg.refresh_from_db()
        self.assertEqual(pkg.quantity_on_hand, Decimal("20.0000"))
        self.assertEqual(pkg.weighted_avg_cost, Decimal("150.0000"))
        sup_res = self.client.get(f"/api/operations/suppliers/{supplier.id}/")
        self.assertEqual(sup_res.data["payable_balance"], "2000.00")
