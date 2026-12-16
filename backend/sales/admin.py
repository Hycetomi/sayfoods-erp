from django.contrib import admin

from .models import (
    Customer,
    CustomerPayment,
    CustomerReturn,
    Order,
    OrderItem,
    PaymentAllocation,
)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "customer_type", "payment_terms", "credit_limit", "assigned_location", "is_active")
    list_filter = ("customer_type", "payment_terms", "assigned_location", "is_active")
    search_fields = ("name", "phone", "email")


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        "order_number",
        "customer",
        "location",
        "channel",
        "status",
        "payment_status",
        "total_amount",
        "amount_allocated",
    )
    list_filter = ("location", "channel", "status", "payment_status")
    search_fields = ("order_number", "customer__name")
    inlines = [OrderItemInline]


@admin.register(CustomerReturn)
class CustomerReturnAdmin(admin.ModelAdmin):
    list_display = ("order", "product_sku", "quantity", "resolution", "stock_disposition", "created_at")
    list_filter = ("resolution", "stock_disposition")


@admin.register(CustomerPayment)
class CustomerPaymentAdmin(admin.ModelAdmin):
    list_display = ("customer", "location", "amount", "payment_method", "status", "logged_by", "verified_by")
    list_filter = ("status", "payment_method", "location")
    search_fields = ("customer__name", "bank_reference", "sender_name")


@admin.register(PaymentAllocation)
class PaymentAllocationAdmin(admin.ModelAdmin):
    list_display = ("payment", "order", "amount_allocated", "created_at")
