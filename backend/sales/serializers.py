from decimal import Decimal

from rest_framework import serializers

from core.models import Location, User
from core.permissions import get_authenticated_user
from inventory.models import ProductSKU
from sales.models import (
    Customer,
    CustomerPayment,
    CustomerReturn,
    Order,
    OrderItem,
    PaymentAllocation,
)
from sales.services import get_customer_outstanding_balance


class CustomerSerializer(serializers.ModelSerializer):
    assigned_location_name = serializers.CharField(
        source="assigned_location.name", read_only=True, default=None
    )
    outstanding_balance = serializers.SerializerMethodField()

    class Meta:
        model = Customer
        fields = [
            "id",
            "name",
            "customer_type",
            "phone",
            "email",
            "address",
            "payment_terms",
            "credit_limit",
            "assigned_location",
            "assigned_location_name",
            "is_active",
            "outstanding_balance",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "outstanding_balance", "created_at", "updated_at"]

    def get_outstanding_balance(self, obj: Customer) -> str:
        orders_total = getattr(obj, "_orders_total", None)
        if orders_total is not None:
            payments_total = getattr(obj, "_payments_total", Decimal("0.00"))
            credits_total = getattr(obj, "_credits_total", Decimal("0.00"))
            payouts_total = getattr(obj, "_payouts_total", Decimal("0.00"))
            return str(
                (orders_total - payments_total - credits_total + payouts_total).quantize(
                    Decimal("0.01")
                )
            )
        return str(get_customer_outstanding_balance(obj))

    def validate(self, attrs):
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            user = get_authenticated_user(request)
            is_admin = bool(user.is_superuser or user.role == User.Role.ADMIN)
            if not is_admin:
                if "credit_limit" in attrs:
                    existing = self.instance.credit_limit if self.instance else None
                    if attrs["credit_limit"] != existing:
                        raise serializers.ValidationError(
                            {"credit_limit": "Only Admin users can set or modify customer credit limits."}
                        )
                if "payment_terms" in attrs:
                    existing_terms = (
                        self.instance.payment_terms
                        if self.instance
                        else Customer.PaymentTerms.POD
                    )
                    if attrs["payment_terms"] != existing_terms:
                        raise serializers.ValidationError(
                            {"payment_terms": "Only Admin users can assign or change credit payment terms."}
                        )
        return attrs


class OrderItemSerializer(serializers.ModelSerializer):
    product_sku_code = serializers.CharField(source="product_sku.sku_code", read_only=True)
    product_sku_name = serializers.CharField(source="product_sku.name", read_only=True)

    class Meta:
        model = OrderItem
        fields = [
            "id",
            "product_sku",
            "product_sku_code",
            "product_sku_name",
            "quantity",
            "unit_price_snapshot",
            "unit_cogs_snapshot",
            "line_total",
        ]
        read_only_fields = fields

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if request and request.user.is_authenticated:
            user = get_authenticated_user(request)
            if not user.is_superuser and user.role == User.Role.BRANCH_SALES_REP:
                data.pop("unit_cogs_snapshot", None)
        return data


class OrderSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    created_by_username = serializers.CharField(source="created_by.username", read_only=True)
    balance_due = serializers.SerializerMethodField()
    items = OrderItemSerializer(many=True, read_only=True)

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "location",
            "location_name",
            "customer",
            "customer_name",
            "channel",
            "status",
            "payment_status",
            "total_amount",
            "amount_allocated",
            "balance_due",
            "credit_limit_overridden",
            "credit_override_by",
            "created_by",
            "created_by_username",
            "voided_by",
            "void_reason",
            "notes",
            "items",
            "created_at",
        ]
        read_only_fields = fields

    def get_balance_due(self, obj: Order) -> str:
        if obj.status == Order.Status.VOIDED:
            return "0.00"
        return str(obj.total_amount - obj.amount_allocated)


class OrderItemCreateSerializer(serializers.Serializer):
    product_sku_id = serializers.UUIDField()
    quantity = serializers.DecimalField(max_digits=14, decimal_places=4, min_value=Decimal("0.0001"))
    unit_price = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, min_value=Decimal("0.00")
    )


class OrderCreateSerializer(serializers.Serializer):
    order_number = serializers.CharField(max_length=48)
    location = serializers.PrimaryKeyRelatedField(queryset=Location.objects.all())
    customer = serializers.PrimaryKeyRelatedField(queryset=Customer.objects.all())
    channel = serializers.ChoiceField(choices=Order.Channel.choices)
    items = OrderItemCreateSerializer(many=True, allow_empty=False)
    override_credit_limit = serializers.BooleanField(default=False)
    notes = serializers.CharField(required=False, allow_blank=True, default="")


class OrderVoidSerializer(serializers.Serializer):
    void_reason = serializers.CharField(min_length=3)


class CustomerReturnSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)
    product_sku_code = serializers.CharField(source="product_sku.sku_code", read_only=True)

    class Meta:
        model = CustomerReturn
        fields = [
            "id",
            "order",
            "order_number",
            "product_sku",
            "product_sku_code",
            "quantity",
            "resolution",
            "stock_disposition",
            "replacement_cogs",
            "credit_amount",
            "refund_paid_out",
            "reason",
            "created_by",
            "created_at",
        ]
        read_only_fields = fields


class CustomerReturnCreateSerializer(serializers.Serializer):
    order = serializers.PrimaryKeyRelatedField(queryset=Order.objects.all())
    product_sku = serializers.PrimaryKeyRelatedField(queryset=ProductSKU.objects.all())
    quantity = serializers.DecimalField(max_digits=14, decimal_places=4, min_value=Decimal("0.0001"))
    resolution = serializers.ChoiceField(
        choices=CustomerReturn.Resolution.choices,
        default=CustomerReturn.Resolution.REPLACEMENT,
    )
    stock_disposition = serializers.ChoiceField(
        choices=CustomerReturn.StockDisposition.choices,
        default=CustomerReturn.StockDisposition.SPOILAGE,
    )
    salvage_sku = serializers.PrimaryKeyRelatedField(
        queryset=ProductSKU.objects.all(), required=False, allow_null=True
    )
    credit_amount = serializers.DecimalField(
        max_digits=14, decimal_places=2, required=False, allow_null=True, min_value=Decimal("0.00")
    )
    reason = serializers.CharField(min_length=3)


class PaymentAllocationSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.order_number", read_only=True)

    class Meta:
        model = PaymentAllocation
        fields = [
            "id",
            "payment",
            "order",
            "order_number",
            "amount_allocated",
            "is_reversed",
            "reversed_at",
            "created_at",
        ]
        read_only_fields = fields


class CustomerPaymentSerializer(serializers.ModelSerializer):
    customer_name = serializers.CharField(source="customer.name", read_only=True)
    location_name = serializers.CharField(source="location.name", read_only=True)
    logged_by_username = serializers.CharField(source="logged_by.username", read_only=True)
    verified_by_username = serializers.CharField(
        source="verified_by.username", read_only=True, default=None
    )
    allocations = PaymentAllocationSerializer(many=True, read_only=True)

    class Meta:
        model = CustomerPayment
        fields = [
            "id",
            "customer",
            "customer_name",
            "location",
            "location_name",
            "amount",
            "unallocated_credit",
            "payment_method",
            "bank_reference",
            "sender_name",
            "receipt_url",
            "status",
            "logged_by",
            "logged_by_username",
            "verified_by",
            "verified_by_username",
            "verified_at",
            "rejection_reason",
            "reversed_by",
            "reversed_at",
            "reversal_reason",
            "allocations",
            "created_at",
        ]
        read_only_fields = fields


class CustomerPaymentLogSerializer(serializers.Serializer):
    customer = serializers.PrimaryKeyRelatedField(queryset=Customer.objects.all())
    location = serializers.PrimaryKeyRelatedField(queryset=Location.objects.all())
    amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.01"))
    payment_method = serializers.ChoiceField(choices=CustomerPayment.PaymentMethod.choices)
    bank_reference = serializers.CharField(max_length=120, required=False, allow_blank=True, default="")
    sender_name = serializers.CharField(max_length=150, required=False, allow_blank=True, default="")
    receipt_url = serializers.URLField(max_length=500, required=False, allow_blank=True, default="")


class CustomerPaymentVerifySerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=["CONFIRM", "REJECT"])
    rejection_reason = serializers.CharField(required=False, allow_blank=True, default="")


class CustomerPaymentReverseSerializer(serializers.Serializer):
    reversal_reason = serializers.CharField(min_length=3)
