from decimal import Decimal
from typing import cast

from django.db.models import DecimalField, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from core.models import User
from core.permissions import IsAdminRole, get_authenticated_user, scope_queryset_by_location
from sales.models import Customer, CustomerPayment, CustomerReturn, Order
from sales.serializers import (
    CustomerPaymentLogSerializer,
    CustomerPaymentReverseSerializer,
    CustomerPaymentSerializer,
    CustomerPaymentVerifySerializer,
    CustomerReturnCreateSerializer,
    CustomerReturnSerializer,
    CustomerSerializer,
    OrderCreateSerializer,
    OrderSerializer,
    OrderVoidSerializer,
)
from sales.services import (
    create_and_confirm_order,
    get_customer_ledger,
    log_customer_payment,
    record_customer_return,
    reverse_customer_payment,
    verify_customer_payment,
    void_order,
)


class CustomerViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = CustomerSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["customer_type", "payment_terms", "assigned_location", "is_active"]
    search_fields = ["name", "phone", "email"]

    def get_queryset(self):
        zero = Value(Decimal("0.00"), output_field=DecimalField(max_digits=14, decimal_places=2))
        orders_sub = (
            Order.objects.filter(customer=OuterRef("pk"), status=Order.Status.CONFIRMED)
            .values("customer")
            .annotate(total=Sum("total_amount"))
            .values("total")[:1]
        )
        payments_sub = (
            CustomerPayment.objects.filter(
                customer=OuterRef("pk"), status=CustomerPayment.Status.CONFIRMED
            )
            .values("customer")
            .annotate(total=Sum("amount"))
            .values("total")[:1]
        )
        credits_sub = (
            CustomerReturn.objects.filter(
                order__customer=OuterRef("pk"),
                order__status=Order.Status.CONFIRMED,
                resolution__in=[
                    CustomerReturn.Resolution.CREDIT_NOTE,
                    CustomerReturn.Resolution.REFUND,
                ],
            )
            .values("order__customer")
            .annotate(total=Sum("credit_amount"))
            .values("total")[:1]
        )
        payouts_sub = (
            CustomerReturn.objects.filter(order__customer=OuterRef("pk"))
            .values("order__customer")
            .annotate(total=Sum("refund_paid_out"))
            .values("total")[:1]
        )
        qs = (
            Customer.objects.select_related("assigned_location")
            .annotate(
                _orders_total=Coalesce(Subquery(orders_sub), zero),
                _payments_total=Coalesce(Subquery(payments_sub), zero),
                _credits_total=Coalesce(Subquery(credits_sub), zero),
                _payouts_total=Coalesce(Subquery(payouts_sub), zero),
            )
            .all()
        )
        user = get_authenticated_user(self.request)
        if user.is_superuser or user.role in (User.Role.ADMIN, User.Role.HQ_MANAGER):
            return qs
        if user.assigned_location is None:
            return qs.none()
        return qs.filter(
            Q(assigned_location=user.assigned_location) | Q(assigned_location__isnull=True)
        )

    @action(detail=True, methods=["get"], url_path="ledger")
    def ledger(self, request, pk=None):
        customer = cast(Customer, self.get_object())
        return Response(get_customer_ledger(customer))


class OrderViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["location", "customer", "channel", "status", "payment_status"]
    search_fields = ["order_number", "customer__name"]

    def get_queryset(self):
        qs = (
            Order.objects.select_related("location", "customer", "created_by")
            .prefetch_related("items__product_sku")
            .all()
        )
        return scope_queryset_by_location(
            qs, get_authenticated_user(self.request), location_field="location"
        )

    def get_serializer_class(self):
        if self.action == "create":
            return OrderCreateSerializer
        if self.action == "void":
            return OrderVoidSerializer
        return OrderSerializer

    def create(self, request, *args, **kwargs):
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        order = create_and_confirm_order(
            **serializer.validated_data,
            created_by=get_authenticated_user(request),
        )
        return Response(
            OrderSerializer(order, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole], url_path="void")
    def void(self, request, pk=None):
        order = cast(Order, self.get_object())
        serializer = OrderVoidSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        voided = void_order(
            order_id=order.id,
            voided_by=get_authenticated_user(request),
            void_reason=serializer.validated_data["void_reason"],
        )
        return Response(
            OrderSerializer(voided, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )


class CustomerReturnViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["order", "resolution", "stock_disposition"]

    def get_queryset(self):
        qs = CustomerReturn.objects.select_related(
            "order", "order__location", "product_sku", "created_by"
        ).all()
        return scope_queryset_by_location(
            qs, get_authenticated_user(self.request), location_field="order__location"
        )

    def get_serializer_class(self):
        if self.action == "create":
            return CustomerReturnCreateSerializer
        return CustomerReturnSerializer

    def create(self, request, *args, **kwargs):
        serializer = CustomerReturnCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = dict(serializer.validated_data)
        order = data.pop("order")
        ret = record_customer_return(
            order_id=order.id,
            **data,
            created_by=get_authenticated_user(request),
        )
        return Response(CustomerReturnSerializer(ret).data, status=status.HTTP_201_CREATED)


class CustomerPaymentViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["customer", "location", "payment_method", "status"]
    search_fields = ["customer__name", "bank_reference", "sender_name"]

    def get_queryset(self):
        qs = (
            CustomerPayment.objects.select_related(
                "customer", "location", "logged_by", "verified_by"
            )
            .prefetch_related("allocations__order")
            .all()
        )
        return scope_queryset_by_location(
            qs, get_authenticated_user(self.request), location_field="location"
        )

    def get_serializer_class(self):
        if self.action == "create":
            return CustomerPaymentLogSerializer
        if self.action == "verify":
            return CustomerPaymentVerifySerializer
        if self.action == "reverse":
            return CustomerPaymentReverseSerializer
        return CustomerPaymentSerializer

    def create(self, request, *args, **kwargs):
        serializer = CustomerPaymentLogSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = log_customer_payment(
            **serializer.validated_data,
            logged_by=get_authenticated_user(request),
        )
        return Response(CustomerPaymentSerializer(payment).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole], url_path="verify")
    def verify(self, request, pk=None):
        payment = cast(CustomerPayment, self.get_object())
        serializer = CustomerPaymentVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        verified = verify_customer_payment(
            payment_id=payment.id,
            action=serializer.validated_data["action"],
            rejection_reason=serializer.validated_data.get("rejection_reason", ""),
            verified_by=get_authenticated_user(request),
        )
        return Response(CustomerPaymentSerializer(verified).data, status=status.HTTP_200_OK)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole], url_path="reverse")
    def reverse(self, request, pk=None):
        payment = cast(CustomerPayment, self.get_object())
        serializer = CustomerPaymentReverseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        reversed_payment = reverse_customer_payment(
            payment_id=payment.id,
            reversed_by=get_authenticated_user(request),
            reversal_reason=serializer.validated_data["reversal_reason"],
        )
        return Response(CustomerPaymentSerializer(reversed_payment).data, status=status.HTTP_200_OK)
