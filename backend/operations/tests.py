from decimal import Decimal

from django.test import TestCase
from rest_framework.exceptions import PermissionDenied, ValidationError

from core.models import Location, Notification, User
from inventory.models import (
    BaseMaterial,
    FinishedStock,
    PackagingMaterial,
    ProductSKU,
    SKUPackagingRecipe,
)
from operations.models import BulkBatch, StockAdjustment, StockTransfer, Supplier
from operations.services import (
    create_stock_adjustment,
    dispatch_stock_transfer,
    execute_processing_run,
    receive_stock_transfer,
    record_bulk_batch,
)


class OperationsServiceTests(TestCase):
    def setUp(self):
        self.hq = Location.objects.create(name="HQ", code="HQ", can_repackage=True)
        self.branch2 = Location.objects.create(name="Branch 2", code="BR2", can_repackage=False)

        self.admin = User.objects.create_user(
            username="admin_ops", password="pw", role=User.Role.ADMIN
        )
        self.manager = User.objects.create_user(
            username="mgr_ops", password="pw", role=User.Role.HQ_MANAGER
        )

        self.eggs = BaseMaterial.objects.create(
            name="Raw Eggs", code="EGG", base_unit=BaseMaterial.BaseUnit.PIECE
        )
        self.farm_a = Supplier.objects.create(name="Farm A", supplier_type=Supplier.SupplierType.FARM)
        self.farm_b = Supplier.objects.create(name="Farm B", supplier_type=Supplier.SupplierType.FARM)

        # Packaging materials at HQ
        self.crate_x12 = PackagingMaterial.objects.create(
            name="x12 Plastic Crate",
            sku_code="PKG-CRATE-12",
            location=self.hq,
            quantity_on_hand=Decimal("50.0000"),
            weighted_avg_cost=Decimal("100.0000"),
            reorder_threshold=Decimal("30.0000"),
        )
        self.master_carton = PackagingMaterial.objects.create(
            name="Master Carton",
            sku_code="PKG-CARTON",
            location=self.hq,
            quantity_on_hand=Decimal("10.0000"),
            weighted_avg_cost=Decimal("500.0000"),
            reorder_threshold=Decimal("2.0000"),
        )

        # SKUs: 1 Carton of x12 Eggs = 288 eggs + 24 crates + 1 master carton
        self.sku_carton = ProductSKU.objects.create(
            name="Carton of x12 Eggs",
            sku_code="SKU-EGG-C12",
            base_material=self.eggs,
            base_units_per_sku=Decimal("288.0000"),
            retail_price=Decimal("45000.00"),
            wholesale_price=Decimal("42000.00"),
        )
        SKUPackagingRecipe.objects.create(
            product_sku=self.sku_carton,
            packaging_material=self.crate_x12,
            quantity_required=Decimal("24.0000"),
        )
        SKUPackagingRecipe.objects.create(
            product_sku=self.sku_carton,
            packaging_material=self.master_carton,
            quantity_required=Decimal("1.0000"),
        )
        self.sku_cracked = ProductSKU.objects.create(
            name="Cracked Eggs (Single)",
            sku_code="SKU-EGG-CRK",
            base_material=self.eggs,
            base_units_per_sku=Decimal("1.0000"),
            is_salvage=True,
            retail_price=Decimal("80.00"),
            wholesale_price=Decimal("70.00"),
        )

    def test_mixed_batch_processing_run_cogs_bom_and_low_stock_alert(self):
        # Batch A: 200 eggs @ 100 each = 20,000; Batch B: 100 eggs @ 130 each = 13,000
        # Weighted avg base unit cost = 33,000 / 300 = 110.0000 per egg
        batch_a = record_bulk_batch(
            batch_code="B-A",
            source_type=BulkBatch.SourceType.EXTERNAL_PURCHASE,
            location=self.hq,
            base_material=self.eggs,
            supplier=self.farm_a,
            initial_quantity=Decimal("200"),
            purchase_cost=Decimal("20000.00"),
            created_by=self.manager,
        )
        batch_b = record_bulk_batch(
            batch_code="B-B",
            source_type=BulkBatch.SourceType.EXTERNAL_PURCHASE,
            location=self.hq,
            base_material=self.eggs,
            supplier=self.farm_b,
            initial_quantity=Decimal("100"),
            purchase_cost=Decimal("13000.00"),
            created_by=self.manager,
        )

        # Outputs: 1 carton (288 eggs) + 10 cracked eggs + 2 spoilage = 300 eggs
        run = execute_processing_run(
            run_code="RUN-001",
            location=self.hq,
            base_material=self.eggs,
            inputs=[
                {"bulk_batch_id": batch_a.id, "quantity_used": Decimal("200")},
                {"bulk_batch_id": batch_b.id, "quantity_used": Decimal("100")},
            ],
            outputs=[
                {"product_sku_id": self.sku_carton.id, "quantity_produced": Decimal("1")},
                {"product_sku_id": self.sku_cracked.id, "quantity_produced": Decimal("10"), "is_salvage": True},
            ],
            spoilage_quantity=Decimal("2"),
            created_by=self.manager,
        )

        # Verify spoilage cost: 2 * 110 = 220.00
        self.assertEqual(run.spoilage_cost, Decimal("220.00"))

        # Verify carton COGS: (288 * 110) + (24 * 100) + (1 * 500) = 31680 + 2400 + 500 = 34580.0000
        carton_stock = FinishedStock.objects.get(location=self.hq, product_sku=self.sku_carton)
        self.assertEqual(carton_stock.quantity_on_hand, Decimal("1.0000"))
        self.assertEqual(carton_stock.weighted_avg_cogs, Decimal("34580.0000"))

        # Verify packaging deducted & low-stock notification triggered for crate_x12 (50 - 24 = 26 <= 30)
        self.crate_x12.refresh_from_db()
        self.assertEqual(self.crate_x12.quantity_on_hand, Decimal("26.0000"))
        self.assertTrue(
            Notification.objects.filter(
                recipient=self.admin,
                notification_type=Notification.NotificationType.LOW_STOCK,
                reference_id=self.crate_x12.id,
            ).exists()
        )

    def test_processing_run_rejects_mass_balance_mismatch_and_non_repackage_branch(self):
        batch = record_bulk_batch(
            batch_code="B-C",
            source_type=BulkBatch.SourceType.EXTERNAL_PURCHASE,
            location=self.hq,
            base_material=self.eggs,
            supplier=self.farm_a,
            initial_quantity=Decimal("300"),
            purchase_cost=Decimal("30000.00"),
            created_by=self.manager,
        )
        with self.assertRaises(ValidationError):
            execute_processing_run(
                run_code="RUN-BAD",
                location=self.hq,
                base_material=self.eggs,
                inputs=[{"bulk_batch_id": batch.id, "quantity_used": Decimal("300")}],
                outputs=[{"product_sku_id": self.sku_carton.id, "quantity_produced": Decimal("1")}],
                spoilage_quantity=Decimal("0"),  # Missing 12 eggs!
                created_by=self.manager,
            )

        with self.assertRaises(PermissionDenied):
            execute_processing_run(
                run_code="RUN-BR2",
                location=self.branch2,
                base_material=self.eggs,
                inputs=[{"bulk_batch_id": batch.id, "quantity_used": Decimal("288")}],
                outputs=[{"product_sku_id": self.sku_carton.id, "quantity_produced": Decimal("1")}],
                created_by=self.manager,
            )

    def test_inter_branch_transfer_and_stock_adjustment(self):
        FinishedStock.objects.create(
            location=self.hq,
            product_sku=self.sku_carton,
            quantity_on_hand=Decimal("10.0000"),
            weighted_avg_cogs=Decimal("34000.0000"),
        )

        transfer = dispatch_stock_transfer(
            transfer_code="TRF-001",
            from_location=self.hq,
            to_location=self.branch2,
            product_sku=self.sku_carton,
            quantity_dispatched=Decimal("5"),
            dispatched_by=self.manager,
        )
        self.assertEqual(transfer.status, StockTransfer.Status.IN_TRANSIT)
        self.assertEqual(transfer.unit_cost_snapshot, Decimal("34000.0000"))

        receive_stock_transfer(
            transfer_id=transfer.id,
            quantity_received_good=Decimal("4"),
            quantity_spoilage=Decimal("1"),
            received_by=self.manager,
        )
        br2_stock = FinishedStock.objects.get(location=self.branch2, product_sku=self.sku_carton)
        self.assertEqual(br2_stock.quantity_on_hand, Decimal("4.0000"))
        self.assertEqual(br2_stock.weighted_avg_cogs, Decimal("34000.0000"))

        # Non-admin cannot approve stock adjustment
        with self.assertRaises(PermissionDenied):
            create_stock_adjustment(
                location=self.branch2,
                product_sku=self.sku_carton,
                quantity_delta=Decimal("-1"),
                reason_code=StockAdjustment.ReasonCode.UNLOGGED_BREAKAGE,
                notes="Dropped crate",
                created_by=self.manager,
                approved_by=self.manager,
            )

        # Admin can approve stock adjustment
        create_stock_adjustment(
            location=self.branch2,
            product_sku=self.sku_carton,
            quantity_delta=Decimal("-1"),
            reason_code=StockAdjustment.ReasonCode.UNLOGGED_BREAKAGE,
            notes="Dropped crate",
            created_by=self.manager,
            approved_by=self.admin,
        )
        br2_stock.refresh_from_db()
        self.assertEqual(br2_stock.quantity_on_hand, Decimal("3.0000"))
