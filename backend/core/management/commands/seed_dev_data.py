from datetime import date
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Location, StaffProfile, User
from inventory.models import (
    BaseMaterial,
    BranchSKUConfig,
    FinishedStock,
    PackagingMaterial,
    ProductSKU,
    SKUPackagingRecipe,
)
from operations.models import BulkBatch, Supplier
from operations.services import record_bulk_batch
from sales.models import Customer, CustomerPayment, Order
from sales.services import create_and_confirm_order, log_customer_payment


class Command(BaseCommand):
    help = "Seed idempotent development data for Sayfoods Integrated ERP"

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Locations
        hq, _ = Location.objects.get_or_create(
            code="HQ",
            defaults={
                "name": "Sayfoods HQ",
                "address": "Plot 14, Industrial Estate, Lagos",
                "can_repackage": True,
            },
        )
        br2, _ = Location.objects.get_or_create(
            code="BR2",
            defaults={
                "name": "Sayfoods Branch 2",
                "address": "22 Allen Avenue, Ikeja, Lagos",
                "can_repackage": False,
            },
        )

        # 2. Users
        admin, created = User.objects.get_or_create(
            username="admin",
            defaults={
                "email": "admin@sayfoods.local",
                "first_name": "Sayfoods",
                "last_name": "Admin",
                "role": User.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            admin.set_password("Sayfoods123!")
            admin.save()

        manager, created = User.objects.get_or_create(
            username="hq_manager",
            defaults={
                "email": "manager@sayfoods.local",
                "first_name": "Chidi",
                "last_name": "Okafor",
                "role": User.Role.HQ_MANAGER,
                "assigned_location": hq,
            },
        )
        if created:
            manager.set_password("Sayfoods123!")
            manager.save()

        rep, created = User.objects.get_or_create(
            username="branch2_rep",
            defaults={
                "email": "rep.br2@sayfoods.local",
                "first_name": "Tunde",
                "last_name": "Adeyemi",
                "role": User.Role.BRANCH_SALES_REP,
                "assigned_location": br2,
            },
        )
        if created:
            rep.set_password("Sayfoods123!")
            rep.save()

        # 3. Staff Profiles (including non-system staff)
        StaffProfile.objects.get_or_create(
            full_name="Amina Musa",
            location=hq,
            defaults={
                "job_title": "Lead Egg Sorter",
                "phone": "08031112233",
                "hire_date": date(2025, 2, 1),
                "base_salary": Decimal("110000.00"),
                "bank_name": "GTBank",
                "bank_account_number": "0123456789",
                "bank_account_name": "Amina Musa",
            },
        )
        StaffProfile.objects.get_or_create(
            full_name="Tunde Adeyemi",
            location=br2,
            defaults={
                "user": rep,
                "job_title": "Branch Sales Rep",
                "phone": "08034445566",
                "hire_date": date(2025, 4, 15),
                "base_salary": Decimal("135000.00"),
                "bank_name": "Access Bank",
                "bank_account_number": "0987654321",
                "bank_account_name": "Tunde Adeyemi",
            },
        )

        # 4. Base Materials
        eggs, _ = BaseMaterial.objects.get_or_create(
            code="EGG",
            defaults={"name": "Raw Eggs", "base_unit": BaseMaterial.BaseUnit.PIECE},
        )
        BaseMaterial.objects.get_or_create(
            code="PALM",
            defaults={"name": "Palm Oil", "base_unit": BaseMaterial.BaseUnit.ML},
        )
        BaseMaterial.objects.get_or_create(
            code="GARRI",
            defaults={"name": "Ijebu Garri", "base_unit": BaseMaterial.BaseUnit.GRAM},
        )

        # 5. Packaging Materials (HQ)
        crate_x12, _ = PackagingMaterial.objects.get_or_create(
            sku_code="PKG-CRATE-12",
            defaults={
                "name": "x12 Plastic Crate",
                "location": hq,
                "quantity_on_hand": Decimal("500.0000"),
                "weighted_avg_cost": Decimal("100.0000"),
                "reorder_threshold": Decimal("100.0000"),
            },
        )
        sticker, _ = PackagingMaterial.objects.get_or_create(
            sku_code="PKG-STICKER",
            defaults={
                "name": "Sayfoods Brand Sticker",
                "location": hq,
                "quantity_on_hand": Decimal("1000.0000"),
                "weighted_avg_cost": Decimal("15.0000"),
                "reorder_threshold": Decimal("200.0000"),
            },
        )
        master_carton, _ = PackagingMaterial.objects.get_or_create(
            sku_code="PKG-CARTON",
            defaults={
                "name": "Master Carton",
                "location": hq,
                "quantity_on_hand": Decimal("100.0000"),
                "weighted_avg_cost": Decimal("500.0000"),
                "reorder_threshold": Decimal("20.0000"),
            },
        )

        # 6. Product SKUs & BOM Recipes
        sku_c12, _ = ProductSKU.objects.get_or_create(
            sku_code="SKU-EGG-C12",
            defaults={
                "name": "Carton of x12 Eggs",
                "base_material": eggs,
                "base_units_per_sku": Decimal("288.0000"),
                "retail_price": Decimal("46000.00"),
                "wholesale_price": Decimal("43000.00"),
                "allow_b2b": True,
                "allow_b2c": True,
            },
        )
        SKUPackagingRecipe.objects.get_or_create(
            product_sku=sku_c12,
            packaging_material=crate_x12,
            defaults={"quantity_required": Decimal("24.0000")},
        )
        SKUPackagingRecipe.objects.get_or_create(
            product_sku=sku_c12,
            packaging_material=sticker,
            defaults={"quantity_required": Decimal("24.0000")},
        )
        SKUPackagingRecipe.objects.get_or_create(
            product_sku=sku_c12,
            packaging_material=master_carton,
            defaults={"quantity_required": Decimal("1.0000")},
        )

        sku_x30, _ = ProductSKU.objects.get_or_create(
            sku_code="SKU-EGG-X30",
            defaults={
                "name": "Open Crate of x30 Eggs",
                "base_material": eggs,
                "base_units_per_sku": Decimal("30.0000"),
                "retail_price": Decimal("5500.00"),
                "wholesale_price": Decimal("5000.00"),
                "allow_b2b": True,
                "allow_b2c": True,
            },
        )
        sku_crk, _ = ProductSKU.objects.get_or_create(
            sku_code="SKU-EGG-CRK",
            defaults={
                "name": "Cracked Eggs (Crate x30)",
                "base_material": eggs,
                "base_units_per_sku": Decimal("30.0000"),
                "is_salvage": True,
                "retail_price": Decimal("3000.00"),
                "wholesale_price": Decimal("2700.00"),
                "allow_b2b": True,
                "allow_b2c": True,
            },
        )

        # Branch SKU visibility: Branch 2 sees open crates & cracked eggs only
        BranchSKUConfig.objects.get_or_create(location=br2, product_sku=sku_x30, defaults={"is_enabled": True})
        BranchSKUConfig.objects.get_or_create(location=br2, product_sku=sku_crk, defaults={"is_enabled": True})
        BranchSKUConfig.objects.get_or_create(location=hq, product_sku=sku_c12, defaults={"is_enabled": True})
        BranchSKUConfig.objects.get_or_create(location=hq, product_sku=sku_x30, defaults={"is_enabled": True})
        BranchSKUConfig.objects.get_or_create(location=hq, product_sku=sku_crk, defaults={"is_enabled": True})

        # 7. Suppliers & Bulk Batches
        farm_a, _ = Supplier.objects.get_or_create(
            name="Ogun Valley Poultry Farm",
            defaults={
                "supplier_type": Supplier.SupplierType.FARM,
                "contact_person": "Mr. Balogun",
                "phone": "08025551100",
            },
        )
        farm_b, _ = Supplier.objects.get_or_create(
            name="Ibadan Golden Farms",
            defaults={
                "supplier_type": Supplier.SupplierType.FARM,
                "contact_person": "Mrs. Olatunji",
                "phone": "08025552200",
            },
        )

        if not BulkBatch.objects.filter(batch_code="BATCH-EGG-001").exists():
            record_bulk_batch(
                batch_code="BATCH-EGG-001",
                source_type=BulkBatch.SourceType.EXTERNAL_PURCHASE,
                location=hq,
                base_material=eggs,
                supplier=farm_a,
                initial_quantity=Decimal("3000"),
                purchase_cost=Decimal("360000.00"),
                created_by=manager,
            )
        if not BulkBatch.objects.filter(batch_code="BATCH-EGG-002").exists():
            record_bulk_batch(
                batch_code="BATCH-EGG-002",
                source_type=BulkBatch.SourceType.EXTERNAL_PURCHASE,
                location=hq,
                base_material=eggs,
                supplier=farm_b,
                initial_quantity=Decimal("1500"),
                purchase_cost=Decimal("187500.00"),
                created_by=manager,
            )

        # 8. Initial Finished Stock
        FinishedStock.objects.get_or_create(
            location=hq,
            product_sku=sku_c12,
            defaults={
                "quantity_on_hand": Decimal("10.0000"),
                "weighted_avg_cogs": Decimal("37820.0000"),
            },
        )
        FinishedStock.objects.get_or_create(
            location=hq,
            product_sku=sku_x30,
            defaults={
                "quantity_on_hand": Decimal("40.0000"),
                "weighted_avg_cogs": Decimal("3650.0000"),
            },
        )
        FinishedStock.objects.get_or_create(
            location=br2,
            product_sku=sku_x30,
            defaults={
                "quantity_on_hand": Decimal("30.0000"),
                "weighted_avg_cogs": Decimal("3650.0000"),
            },
        )
        FinishedStock.objects.get_or_create(
            location=br2,
            product_sku=sku_crk,
            defaults={
                "quantity_on_hand": Decimal("5.0000"),
                "weighted_avg_cogs": Decimal("2000.0000"),
            },
        )

        # 9. Customers
        b2b_client, _ = Customer.objects.get_or_create(
            name="FreshMart Supermarkets",
            defaults={
                "customer_type": Customer.CustomerType.B2B,
                "phone": "08091110000",
                "payment_terms": Customer.PaymentTerms.BI_WEEKLY,
                "credit_limit": Decimal("500000.00"),
                "assigned_location": hq,
            },
        )
        Customer.objects.get_or_create(
            name="Lagos Bakery Hub",
            defaults={
                "customer_type": Customer.CustomerType.B2B,
                "phone": "08092220000",
                "payment_terms": Customer.PaymentTerms.MONTHLY,
                "credit_limit": Decimal("300000.00"),
                "assigned_location": br2,
            },
        )
        Customer.objects.get_or_create(
            name="Walk-In Retail Customer",
            defaults={
                "customer_type": Customer.CustomerType.B2C,
                "payment_terms": Customer.PaymentTerms.POD,
                "assigned_location": br2,
            },
        )

        # 10. Sample Order & Pending Bank Transfer for immediate UI demo
        if not Order.objects.filter(order_number="ORD-DEMO-001").exists():
            create_and_confirm_order(
                order_number="ORD-DEMO-001",
                location=hq,
                customer=b2b_client,
                channel=Order.Channel.B2B,
                items=[{"product_sku_id": sku_c12.id, "quantity": Decimal("2")}],
                created_by=manager,
            )

        if not CustomerPayment.objects.filter(bank_reference="GTB-DEMO-001").exists():
            log_customer_payment(
                customer=b2b_client,
                location=hq,
                amount=Decimal("86000.00"),
                payment_method=CustomerPayment.PaymentMethod.BANK_TRANSFER,
                bank_reference="GTB-DEMO-001",
                sender_name="FreshMart Supermarkets Ltd",
                receipt_url="https://r2.sayfoods.local/demo-receipt.png",
                logged_by=manager,
            )

        self.stdout.write(self.style.SUCCESS("Sayfoods ERP dev data seeded successfully!"))
        self.stdout.write("Accounts (password: Sayfoods123!):")
        self.stdout.write("  - admin        (ADMIN)")
        self.stdout.write("  - hq_manager   (HQ_MANAGER -> Sayfoods HQ)")
        self.stdout.write("  - branch2_rep  (BRANCH_SALES_REP -> Sayfoods Branch 2)")
