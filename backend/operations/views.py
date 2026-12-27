from decimal import Decimal
from typing import cast

from django.db.models import DecimalField, OuterRef, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from rest_framework import mixins, permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response

from core.models import User
from core.permissions import IsAdminRole, IsHQManagerOrAdmin, get_authenticated_user
from finance.models import SupplierPayment
from operations.models import (
    BulkBatch,
    PackagingPurchase,
    ProcessingRun,
    StockAdjustment,
    StockTransfer,
    Supplier,
)
from operations.serializers import (
    BulkBatchCreateSerializer,
    BulkBatchSerializer,
    PackagingPurchaseCreateSerializer,
    PackagingPurchaseSerializer,
    ProcessingRunExecuteSerializer,
    ProcessingRunSerializer,
    StockAdjustmentCreateSerializer,
    StockAdjustmentSerializer,
    StockTransferDispatchSerializer,
    StockTransferReceiveSerializer,
    StockTransferSerializer,
    SupplierSerializer,
)
from operations.services import (
    create_stock_adjustment,
    dispatch_stock_transfer,
    execute_processing_run,
    receive_stock_transfer,
    record_bulk_batch,
    record_packaging_purchase,
)


class SupplierViewSet(viewsets.ModelViewSet):
    serializer_class = SupplierSerializer
    permission_classes = [IsHQManagerOrAdmin]
    filterset_fields = ["supplier_type", "is_active"]
    search_fields = ["name", "contact_person", "phone"]

    def get_queryset(self):
        zero = Value(Decimal("0.00"), output_field=DecimalField(max_digits=14, decimal_places=2))
        bulk_sub = (
            BulkBatch.objects.filter(
                supplier=OuterRef("pk"), source_type=BulkBatch.SourceType.EXTERNAL_PURCHASE
            )
            .values("supplier")
            .annotate(total=Sum("total_cost"))
            .values("total")[:1]
        )
        pkg_sub = (
            PackagingPurchase.objects.filter(supplier=OuterRef("pk"))
            .values("supplier")
            .annotate(total=Sum("total_cost"))
            .values("total")[:1]
        )
        paid_sub = (
            SupplierPayment.objects.filter(
                supplier=OuterRef("pk"), status=SupplierPayment.Status.PAID
            )
            .values("supplier")
            .annotate(total=Sum("amount"))
            .values("total")[:1]
        )
        return Supplier.objects.annotate(
            _bulk_billed=Coalesce(Subquery(bulk_sub), zero),
            _pkg_billed=Coalesce(Subquery(pkg_sub), zero),
            _total_paid=Coalesce(Subquery(paid_sub), zero),
        ).all()


class BulkBatchViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = BulkBatch.objects.select_related(
        "location", "base_material", "supplier", "created_by"
    ).all()
    permission_classes = [IsHQManagerOrAdmin]
    filterset_fields = ["source_type", "location", "base_material", "supplier"]
    search_fields = ["batch_code", "notes"]

    def get_serializer_class(self):
        if self.action == "create":
            return BulkBatchCreateSerializer
        return BulkBatchSerializer

    def create(self, request, *args, **kwargs):
        serializer = BulkBatchCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        batch = record_bulk_batch(
            **serializer.validated_data,
            created_by=get_authenticated_user(request),
        )
        return Response(BulkBatchSerializer(batch).data, status=status.HTTP_201_CREATED)


class ProcessingRunViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = (
        ProcessingRun.objects.select_related("location", "base_material", "created_by")
        .prefetch_related("inputs__bulk_batch", "outputs__product_sku")
        .all()
    )
    permission_classes = [IsHQManagerOrAdmin]
    filterset_fields = ["location", "base_material", "status"]
    search_fields = ["run_code", "notes"]

    def get_serializer_class(self):
        if self.action == "create":
            return ProcessingRunExecuteSerializer
        return ProcessingRunSerializer

    def create(self, request, *args, **kwargs):
        serializer = ProcessingRunExecuteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        run = execute_processing_run(
            **serializer.validated_data,
            created_by=get_authenticated_user(request),
        )
        return Response(ProcessingRunSerializer(run).data, status=status.HTTP_201_CREATED)


class StockTransferViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["from_location", "to_location", "product_sku", "status"]
    search_fields = ["transfer_code", "notes"]

    def get_queryset(self):
        qs = StockTransfer.objects.select_related(
            "from_location", "to_location", "product_sku", "dispatched_by", "received_by"
        ).all()
        user = get_authenticated_user(self.request)
        if user.is_superuser or user.role in (User.Role.ADMIN, User.Role.HQ_MANAGER):
            return qs
        if user.assigned_location is None:
            return qs.none()
        return qs.filter(
            Q(from_location=user.assigned_location) | Q(to_location=user.assigned_location)
        )

    def get_serializer_class(self):
        if self.action == "create":
            return StockTransferDispatchSerializer
        if self.action == "receive":
            return StockTransferReceiveSerializer
        return StockTransferSerializer

    def create(self, request, *args, **kwargs):
        serializer = StockTransferDispatchSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = get_authenticated_user(request)
        from_loc = serializer.validated_data["from_location"]
        if (
            user.role == User.Role.BRANCH_SALES_REP
            and not user.is_superuser
            and (user.assigned_location is None or user.assigned_location.id != from_loc.id)
        ):
            raise PermissionDenied("Branch Sales Reps can only dispatch transfers from their own branch.")

        transfer = dispatch_stock_transfer(
            **serializer.validated_data,
            dispatched_by=user,
        )
        return Response(StockTransferSerializer(transfer).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="receive")
    def receive(self, request, pk=None):
        transfer = cast(StockTransfer, self.get_object())
        user = get_authenticated_user(request)
        if (
            user.role == User.Role.BRANCH_SALES_REP
            and not user.is_superuser
            and (user.assigned_location is None or user.assigned_location.id != transfer.to_location.id)
        ):
            raise PermissionDenied("Branch Sales Reps can only receive transfers destined for their own branch.")

        serializer = StockTransferReceiveSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        updated = receive_stock_transfer(
            transfer_id=transfer.id,
            **serializer.validated_data,
            received_by=user,
        )
        return Response(StockTransferSerializer(updated).data, status=status.HTTP_200_OK)


class StockAdjustmentViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = StockAdjustment.objects.select_related(
        "location", "product_sku", "created_by", "approved_by"
    ).all()
    permission_classes = [IsAdminRole]
    filterset_fields = ["location", "product_sku", "reason_code"]

    def get_serializer_class(self):
        if self.action == "create":
            return StockAdjustmentCreateSerializer
        return StockAdjustmentSerializer

    def create(self, request, *args, **kwargs):
        serializer = StockAdjustmentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = get_authenticated_user(request)
        adj = create_stock_adjustment(
            **serializer.validated_data,
            created_by=user,
            approved_by=user,
        )
        return Response(StockAdjustmentSerializer(adj).data, status=status.HTTP_201_CREATED)


class PackagingPurchaseViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = PackagingPurchase.objects.select_related(
        "location", "packaging_material", "supplier", "created_by"
    ).all()
    permission_classes = [IsHQManagerOrAdmin]
    filterset_fields = ["location", "packaging_material", "supplier"]
    search_fields = ["purchase_code", "notes"]

    def get_serializer_class(self):
        if self.action == "create":
            return PackagingPurchaseCreateSerializer
        return PackagingPurchaseSerializer

    def create(self, request, *args, **kwargs):
        serializer = PackagingPurchaseCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        purchase = record_packaging_purchase(
            **serializer.validated_data,
            created_by=get_authenticated_user(request),
        )
        return Response(PackagingPurchaseSerializer(purchase).data, status=status.HTTP_201_CREATED)
