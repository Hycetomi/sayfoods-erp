from decimal import Decimal

from django.conf import settings
from django.db import models

from core.models import Location, UUIDTimeStampedModel
from inventory.models import ProductSKU


class Customer(UUIDTimeStampedModel):
    class CustomerType(models.TextChoices):
        B2B = "B2B", "B2B (Wholesale)"
        B2C = "B2C", "B2C (Retail)"

    class PaymentTerms(models.TextChoices):
        POD = "POD", "Pay on Delivery"
        BI_WEEKLY = "BI_WEEKLY", "Bi-Weekly"
        MONTHLY = "MONTHLY", "Monthly"
        PAY_AS_YOU_SELL = "PAY_AS_YOU_SELL", "Pay-As-You-Sell"

    name = models.CharField(max_length=150)
    customer_type = models.CharField(
        max_length=8,
        choices=CustomerType.choices,
        default=CustomerType.B2C,
    )
    phone = models.CharField(max_length=32, blank=True)
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    payment_terms = models.CharField(
        max_length=20,
        choices=PaymentTerms.choices,
        default=PaymentTerms.POD,
    )
    credit_limit = models.DecimalField(
        max_digits=14, decimal_places=2, null=True, blank=True
    )
    assigned_location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="customers",
    )
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.customer_type})"


class Order(UUIDTimeStampedModel):
    class Channel(models.TextChoices):
        B2B = "B2B", "B2B"
        B2C = "B2C", "B2C"

    class Status(models.TextChoices):
        CONFIRMED = "CONFIRMED", "Confirmed"
        VOIDED = "VOIDED", "Voided"

    class PaymentStatus(models.TextChoices):
        UNPAID = "UNPAID", "Unpaid"
        PARTIAL = "PARTIAL", "Partial"
        PAID = "PAID", "Paid"

    order_number = models.CharField(max_length=48, unique=True)
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="orders",
    )
    channel = models.CharField(max_length=8, choices=Channel.choices)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.CONFIRMED,
    )
    payment_status = models.CharField(
        max_length=16,
        choices=PaymentStatus.choices,
        default=PaymentStatus.UNPAID,
    )
    total_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    amount_allocated = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    credit_limit_overridden = models.BooleanField(default=False)
    credit_override_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="credit_overridden_orders",
    )
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_orders",
    )
    voided_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="voided_orders",
    )
    void_reason = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.order_number} - {self.customer.name}"


class OrderItem(UUIDTimeStampedModel):
    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="items",
    )
    product_sku = models.ForeignKey(
        ProductSKU,
        on_delete=models.PROTECT,
        related_name="order_items",
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4)
    unit_price_snapshot = models.DecimalField(max_digits=14, decimal_places=2)
    unit_cogs_snapshot = models.DecimalField(max_digits=12, decimal_places=4)
    line_total = models.DecimalField(max_digits=14, decimal_places=2)

    def __str__(self):
        return f"{self.order.order_number} | {self.product_sku.sku_code} x {self.quantity}"


class CustomerReturn(UUIDTimeStampedModel):
    class Resolution(models.TextChoices):
        REPLACEMENT = "REPLACEMENT", "Replacement"
        CREDIT_NOTE = "CREDIT_NOTE", "Credit Note"
        REFUND = "REFUND", "Refund"

    class StockDisposition(models.TextChoices):
        RESTOCK = "RESTOCK", "Restock"
        SALVAGE = "SALVAGE", "Salvage"
        SPOILAGE = "SPOILAGE", "Spoilage"

    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="returns",
    )
    product_sku = models.ForeignKey(
        ProductSKU,
        on_delete=models.PROTECT,
        related_name="customer_returns",
    )
    quantity = models.DecimalField(max_digits=14, decimal_places=4)
    resolution = models.CharField(
        max_length=16,
        choices=Resolution.choices,
        default=Resolution.REPLACEMENT,
    )
    stock_disposition = models.CharField(
        max_length=16,
        choices=StockDisposition.choices,
        default=StockDisposition.SPOILAGE,
    )
    replacement_cogs = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    credit_amount = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    refund_paid_out = models.DecimalField(
        max_digits=14,
        decimal_places=2,
        default=Decimal("0.00"),
        help_text="Cash handed back to the customer for a REFUND on an already-paid order.",
    )
    reason = models.TextField()
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_returns",
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Return on {self.order.order_number} ({self.resolution})"


class CustomerPayment(UUIDTimeStampedModel):
    class PaymentMethod(models.TextChoices):
        BANK_TRANSFER = "BANK_TRANSFER", "Bank Transfer"
        POS = "POS", "POS"
        CASH = "CASH", "Cash (Admin Override)"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending Verification"
        CONFIRMED = "CONFIRMED", "Confirmed"
        REJECTED = "REJECTED", "Rejected"
        REVERSED = "REVERSED", "Reversed"

    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="payments",
    )
    location = models.ForeignKey(
        Location,
        on_delete=models.PROTECT,
        related_name="customer_payments",
    )
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    unallocated_credit = models.DecimalField(
        max_digits=14, decimal_places=2, default=Decimal("0.00")
    )
    payment_method = models.CharField(
        max_length=16,
        choices=PaymentMethod.choices,
        default=PaymentMethod.BANK_TRANSFER,
    )
    bank_reference = models.CharField(max_length=120, blank=True)
    sender_name = models.CharField(max_length=150, blank=True)
    receipt_url = models.URLField(max_length=500, blank=True)
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.PENDING,
    )
    logged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="logged_customer_payments",
    )
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="verified_customer_payments",
    )
    verified_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(blank=True)
    reversed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reversed_customer_payments",
    )
    reversed_at = models.DateTimeField(null=True, blank=True)
    reversal_reason = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.customer.name} - {self.amount} ({self.status})"


class PaymentAllocation(UUIDTimeStampedModel):
    payment = models.ForeignKey(
        CustomerPayment,
        on_delete=models.PROTECT,
        related_name="allocations",
    )
    order = models.ForeignKey(
        Order,
        on_delete=models.PROTECT,
        related_name="payment_allocations",
    )
    amount_allocated = models.DecimalField(max_digits=14, decimal_places=2)
    is_reversed = models.BooleanField(default=False)
    reversed_at = models.DateTimeField(null=True, blank=True)
    reversed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="reversed_payment_allocations",
    )

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.amount_allocated} -> {self.order.order_number}"
