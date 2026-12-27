"""Atomic service functions for Bulk-to-Pack Processing Runs, Transfers, and Adjustments."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from core.models import Location, Notification, User
from inventory.models import (
    BaseMaterial,
    FinishedStock,
    PackagingMaterial,
    ProductSKU,
    SKUPackagingRecipe,
)
from operations.models import (
    BulkBatch,
    PackagingPurchase,
    ProcessingRun,
    ProcessingRunInput,
    ProcessingRunOutput,
    StockAdjustment,
    StockTransfer,
    Supplier,
)

MONEY_QUANT = Decimal("0.01")
UNIT_QUANT = Decimal("0.0001")


def _q_money(val: Decimal) -> Decimal:
    return val.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def _q_unit(val: Decimal) -> Decimal:
    return val.quantize(UNIT_QUANT, rounding=ROUND_HALF_UP)


def convert_sku_to_salvage_units(
    *,
    source_sku: ProductSKU,
    source_qty: Decimal,
    source_unit_cost: Decimal,
    salvage_sku: ProductSKU,
) -> tuple[Decimal, Decimal]:
    """Convert broken/salvage source SKU units into salvage SKU units and cost via base_units_per_sku."""
    if salvage_sku.base_material.id != source_sku.base_material.id:
        raise ValidationError(
            {
                "salvage_sku": (
                    f"Salvage SKU {salvage_sku.sku_code} does not match base material "
                    f"of {source_sku.sku_code}."
                )
            }
        )
    total_base_units = source_qty * source_sku.base_units_per_sku
    salvage_qty = _q_unit(total_base_units / salvage_sku.base_units_per_sku)
    base_unit_cost = source_unit_cost / source_sku.base_units_per_sku
    salvage_unit_cost = _q_unit(base_unit_cost * salvage_sku.base_units_per_sku)
    return salvage_qty, salvage_unit_cost


def _update_finished_stock_weighted_avg(
    location: Location,
    product_sku: ProductSKU,
    added_qty: Decimal,
    added_unit_cogs: Decimal,
) -> FinishedStock:
    """Lock and increment FinishedStock using weighted-average COGS."""
    stock, created = FinishedStock.objects.select_for_update().get_or_create(
        location=location,
        product_sku=product_sku,
        defaults={
            "quantity_on_hand": Decimal("0.0000"),
            "weighted_avg_cogs": Decimal("0.0000"),
        },
    )
    old_qty = stock.quantity_on_hand
    old_cogs = stock.weighted_avg_cogs
    new_qty = _q_unit(old_qty + added_qty)
    if new_qty > 0:
        total_val = (old_qty * old_cogs) + (added_qty * added_unit_cogs)
        stock.weighted_avg_cogs = _q_unit(total_val / new_qty)
    stock.quantity_on_hand = new_qty
    stock.save(update_fields=["quantity_on_hand", "weighted_avg_cogs", "updated_at"])
    return stock


@transaction.atomic
def record_bulk_batch(
    *,
    batch_code: str,
    source_type: str,
    location: Location,
    base_material: BaseMaterial,
    initial_quantity: Decimal,
    created_by: User,
    supplier: Supplier | None = None,
    purchase_cost: Decimal = Decimal("0.00"),
    labor_cost: Decimal = Decimal("0.00"),
    energy_cost: Decimal = Decimal("0.00"),
    received_at=None,
    notes: str = "",
) -> BulkBatch:
    """Record external farm/commodity purchase or in-house production BulkBatch."""
    if initial_quantity <= 0:
        raise ValidationError({"initial_quantity": "Quantity must be greater than zero."})

    if source_type == BulkBatch.SourceType.EXTERNAL_PURCHASE and supplier is None:
        raise ValidationError({"supplier": "Supplier is required for external purchases."})

    if purchase_cost < 0 or labor_cost < 0 or energy_cost < 0:
        raise ValidationError("Costs cannot be negative.")

    total_cost = _q_money(purchase_cost + labor_cost + energy_cost)
    unit_cost = _q_unit(total_cost / initial_quantity)

    return BulkBatch.objects.create(
        batch_code=batch_code,
        source_type=source_type,
        location=location,
        base_material=base_material,
        supplier=supplier,
        initial_quantity=_q_unit(initial_quantity),
        remaining_quantity=_q_unit(initial_quantity),
        total_cost=total_cost,
        unit_cost=unit_cost,
        labor_cost=_q_money(labor_cost),
        energy_cost=_q_money(energy_cost),
        received_at=received_at or timezone.now(),
        notes=notes,
        created_by=created_by,
    )


@transaction.atomic
def record_packaging_purchase(
    *,
    purchase_code: str,
    location: Location,
    packaging_material: PackagingMaterial,
    supplier: Supplier,
    quantity: Decimal,
    total_cost: Decimal,
    created_by: User,
    received_at=None,
    notes: str = "",
) -> PackagingPurchase:
    """Record a packaging restock purchase, updating weighted_avg_cost & quantity_on_hand atomically."""
    qty = _q_unit(quantity)
    if qty <= 0:
        raise ValidationError({"quantity": "Quantity must be greater than zero."})
    cost = _q_money(total_cost)
    if cost < 0:
        raise ValidationError({"total_cost": "Total cost cannot be negative."})

    pkg = PackagingMaterial.objects.select_for_update().select_related("location").get(
        id=packaging_material.id
    )
    if pkg.location.id != location.id:
        raise ValidationError(
            {"packaging_material": f"{pkg.name} is stocked at {pkg.location.name}, not {location.name}."}
        )

    unit_cost = _q_unit(cost / qty)
    old_qty = pkg.quantity_on_hand
    old_cost = pkg.weighted_avg_cost
    new_qty = _q_unit(old_qty + qty)
    if new_qty > 0:
        pkg.weighted_avg_cost = _q_unit(((old_qty * old_cost) + (qty * unit_cost)) / new_qty)
    pkg.quantity_on_hand = new_qty
    pkg.save(update_fields=["quantity_on_hand", "weighted_avg_cost", "updated_at"])

    return PackagingPurchase.objects.create(
        purchase_code=purchase_code,
        location=location,
        packaging_material=pkg,
        supplier=supplier,
        quantity=qty,
        total_cost=cost,
        unit_cost=unit_cost,
        received_at=received_at or timezone.now(),
        notes=notes,
        created_by=created_by,
    )


@transaction.atomic
def execute_processing_run(
    *,
    run_code: str,
    location: Location,
    base_material: BaseMaterial,
    inputs: list[dict[str, Any]],
    outputs: list[dict[str, Any]],
    created_by: User,
    spoilage_quantity: Decimal = Decimal("0.0000"),
    notes: str = "",
) -> ProcessingRun:
    """
    Execute an atomic Universal Bulk-to-Pack Processing Run (HQ Only):
    - Validates location.can_repackage
    - Locks and deducts mixed BulkBatch inputs
    - Computes weighted-average base unit cost across all input batches
    - Validates exact mass balance: sum(outputs base units) + spoilage == sum(inputs)
    - Locks and deducts BOM PackagingMaterials per output SKU
    - Credits FinishedStock with True COGS (material + packaging)
    """
    if not location.can_repackage:
        raise PermissionDenied("Repackaging / sorting runs are only allowed at locations with can_repackage=True.")

    if not inputs:
        raise ValidationError({"inputs": "At least one bulk batch input is required."})
    if not outputs:
        raise ValidationError({"outputs": "At least one finished or salvage output is required."})
    if spoilage_quantity < 0:
        raise ValidationError({"spoilage_quantity": "Spoilage quantity cannot be negative."})

    # Lock all input BulkBatches in deterministic order to avoid deadlocks
    batch_ids = sorted({str(item["bulk_batch_id"]) for item in inputs})
    locked_batches = {
        str(b.id): b
        for b in BulkBatch.objects.select_for_update()
        .select_related("location", "base_material")
        .filter(id__in=batch_ids)
        .order_by("id")
    }
    if len(locked_batches) != len(batch_ids):
        raise ValidationError({"inputs": "One or more bulk batches were not found."})

    total_input_units = Decimal("0.0000")
    total_input_cost = Decimal("0.0000")
    input_plan = []

    for item in inputs:
        batch = locked_batches[str(item["bulk_batch_id"])]
        qty_used = _q_unit(Decimal(str(item["quantity_used"])))
        if qty_used <= 0:
            raise ValidationError({"inputs": "Each input quantity_used must be greater than zero."})
        if batch.location.id != location.id:
            raise ValidationError({"inputs": f"Batch {batch.batch_code} does not belong to {location.name}."})
        if batch.base_material.id != base_material.id:
            raise ValidationError({"inputs": f"Batch {batch.batch_code} does not match base material {base_material.name}."})
        if batch.remaining_quantity < qty_used:
            raise ValidationError(
                {"inputs": f"Insufficient remaining quantity in batch {batch.batch_code} (available: {batch.remaining_quantity})."}
            )
        total_input_units += qty_used
        total_input_cost += qty_used * batch.unit_cost
        input_plan.append((batch, qty_used))

    weighted_base_unit_cost = _q_unit(total_input_cost / total_input_units)

    # Validate outputs and mass balance
    sku_ids = sorted({str(item["product_sku_id"]) for item in outputs})
    skus_by_id = {
        str(s.id): s
        for s in ProductSKU.objects.select_related("base_material").filter(id__in=sku_ids)
    }
    if len(skus_by_id) != len(sku_ids):
        raise ValidationError({"outputs": "One or more output SKUs were not found."})

    total_output_base_units = Decimal("0.0000")
    output_plan = []
    for item in outputs:
        sku = skus_by_id[str(item["product_sku_id"])]
        qty_produced = _q_unit(Decimal(str(item["quantity_produced"])))
        if qty_produced <= 0:
            raise ValidationError({"outputs": "Each output quantity_produced must be greater than zero."})
        if sku.base_material.id != base_material.id:
            raise ValidationError({"outputs": f"SKU {sku.sku_code} does not use base material {base_material.name}."})
        base_units_consumed = _q_unit(qty_produced * sku.base_units_per_sku)
        total_output_base_units += base_units_consumed
        is_salvage = bool(item.get("is_salvage", sku.is_salvage))
        output_plan.append((sku, qty_produced, base_units_consumed, is_salvage))

    spoilage_qty_q = _q_unit(spoilage_quantity)
    accounted_units = _q_unit(total_output_base_units + spoilage_qty_q)
    if accounted_units != _q_unit(total_input_units):
        raise ValidationError(
            {
                "outputs": (
                    f"Mass balance mismatch: inputs ({_q_unit(total_input_units)}) must equal "
                    f"outputs ({total_output_base_units}) + spoilage ({spoilage_qty_q}) = {accounted_units}."
                )
            }
        )

    # Lock all required BOM PackagingMaterials
    recipes = list(
        SKUPackagingRecipe.objects.select_related("product_sku", "packaging_material")
        .filter(product_sku_id__in=sku_ids)
        .order_by("packaging_material_id")
    )
    recipes_by_sku: dict[str, list[SKUPackagingRecipe]] = {}
    packaging_ids = set()
    for recipe in recipes:
        recipes_by_sku.setdefault(str(recipe.product_sku.id), []).append(recipe)
        packaging_ids.add(recipe.packaging_material.id)

    locked_packaging = {
        p.id: p
        for p in PackagingMaterial.objects.select_for_update()
        .select_related("location")
        .filter(id__in=sorted(packaging_ids))
        .order_by("id")
    }

    # Verify total packaging needed across all outputs before mutating
    packaging_needed: dict[Any, Decimal] = {}
    for sku, qty_produced, _, _ in output_plan:
        for recipe in recipes_by_sku.get(str(sku.id), []):
            pkg = locked_packaging[recipe.packaging_material.id]
            if pkg.location.id != location.id:
                raise ValidationError(
                    {"outputs": f"Packaging material {pkg.name} is not stocked at {location.name}."}
                )
            req = _q_unit(recipe.quantity_required * qty_produced)
            packaging_needed[pkg.id] = packaging_needed.get(pkg.id, Decimal("0.0000")) + req

    for pkg_id, req_qty in packaging_needed.items():
        pkg = locked_packaging[pkg_id]
        if pkg.quantity_on_hand < req_qty:
            raise ValidationError(
                {"outputs": f"Insufficient packaging stock for {pkg.name}: need {req_qty}, have {pkg.quantity_on_hand}."}
            )

    # Create ProcessingRun header
    spoilage_cost = _q_money(spoilage_qty_q * weighted_base_unit_cost)
    run = ProcessingRun.objects.create(
        run_code=run_code,
        location=location,
        base_material=base_material,
        status=ProcessingRun.Status.COMPLETED,
        spoilage_quantity=spoilage_qty_q,
        spoilage_cost=spoilage_cost,
        notes=notes,
        created_by=created_by,
    )

    # Deduct bulk batches & record inputs
    for batch, qty_used in input_plan:
        batch.remaining_quantity = _q_unit(batch.remaining_quantity - qty_used)
        batch.save(update_fields=["remaining_quantity", "updated_at"])
        ProcessingRunInput.objects.create(
            processing_run=run,
            bulk_batch=batch,
            quantity_used=qty_used,
            unit_cost_snapshot=batch.unit_cost,
        )

    # Deduct packaging stock & notify Admin on low-stock reorder threshold
    low_stock_items = []
    for pkg_id, req_qty in packaging_needed.items():
        pkg = locked_packaging[pkg_id]
        pkg.quantity_on_hand = _q_unit(pkg.quantity_on_hand - req_qty)
        pkg.save(update_fields=["quantity_on_hand", "updated_at"])
        if pkg.quantity_on_hand <= pkg.reorder_threshold:
            low_stock_items.append(pkg)

    if low_stock_items:
        admins = list(User.objects.filter(role=User.Role.ADMIN, is_active=True))
        for pkg in low_stock_items:
            for admin_user in admins:
                Notification.objects.create(
                    recipient=admin_user,
                    notification_type=Notification.NotificationType.LOW_STOCK,
                    title=f"Low Packaging Stock: {pkg.name}",
                    message=(
                        f"{pkg.name} ({pkg.sku_code}) at {location.name} is at "
                        f"{pkg.quantity_on_hand} (threshold: {pkg.reorder_threshold})."
                    ),
                    reference_id=pkg.id,
                )

    # Record outputs & credit FinishedStock with True COGS
    for sku, qty_produced, base_units_consumed, is_salvage in output_plan:
        packaging_cost_total = Decimal("0.0000")
        for recipe in recipes_by_sku.get(str(sku.id), []):
            pkg = locked_packaging[recipe.packaging_material.id]
            packaging_cost_total += recipe.quantity_required * qty_produced * pkg.weighted_avg_cost

        packaging_cost_money = _q_money(packaging_cost_total)
        material_cost = base_units_consumed * weighted_base_unit_cost
        unit_cogs = _q_unit((material_cost + packaging_cost_total) / qty_produced)

        ProcessingRunOutput.objects.create(
            processing_run=run,
            product_sku=sku,
            quantity_produced=qty_produced,
            base_units_consumed=base_units_consumed,
            packaging_cost_total=packaging_cost_money,
            unit_cogs_snapshot=unit_cogs,
            is_salvage=is_salvage,
        )
        _update_finished_stock_weighted_avg(
            location=location,
            product_sku=sku,
            added_qty=qty_produced,
            added_unit_cogs=unit_cogs,
        )

    return run


@transaction.atomic
def dispatch_stock_transfer(
    *,
    transfer_code: str,
    from_location: Location,
    to_location: Location,
    product_sku: ProductSKU,
    quantity_dispatched: Decimal,
    dispatched_by: User,
    notes: str = "",
) -> StockTransfer:
    """Step 1 of Inter-Branch Transfer: Deduct source stock at cost and mark IN_TRANSIT."""
    if from_location.id == to_location.id:
        raise ValidationError("Source and destination locations must be different.")
    qty = _q_unit(quantity_dispatched)
    if qty <= 0:
        raise ValidationError({"quantity_dispatched": "Quantity must be greater than zero."})

    try:
        source_stock = FinishedStock.objects.select_for_update().get(
            location=from_location,
            product_sku=product_sku,
        )
    except FinishedStock.DoesNotExist:
        raise ValidationError("No finished stock available at the source location for this SKU.")

    if source_stock.quantity_on_hand < qty:
        raise ValidationError(
            f"Insufficient stock at {from_location.name}: available {source_stock.quantity_on_hand}, requested {qty}."
        )

    source_stock.quantity_on_hand = _q_unit(source_stock.quantity_on_hand - qty)
    source_stock.save(update_fields=["quantity_on_hand", "updated_at"])

    return StockTransfer.objects.create(
        transfer_code=transfer_code,
        from_location=from_location,
        to_location=to_location,
        product_sku=product_sku,
        quantity_dispatched=qty,
        unit_cost_snapshot=source_stock.weighted_avg_cogs,
        status=StockTransfer.Status.IN_TRANSIT,
        dispatched_by=dispatched_by,
        notes=notes,
    )


@transaction.atomic
def receive_stock_transfer(
    *,
    transfer_id,
    quantity_received_good: Decimal,
    received_by: User,
    quantity_salvage: Decimal = Decimal("0.0000"),
    quantity_spoilage: Decimal = Decimal("0.0000"),
    salvage_sku: ProductSKU | None = None,
    notes: str = "",
) -> StockTransfer:
    """Step 2 of Inter-Branch Transfer: Receive good stock at original cost and log in-transit salvage/spoilage."""
    transfer = StockTransfer.objects.select_for_update().select_related(
        "to_location", "product_sku"
    ).get(id=transfer_id)

    if transfer.status != StockTransfer.Status.IN_TRANSIT:
        raise ValidationError(f"Transfer {transfer.transfer_code} cannot be received (status={transfer.status}).")

    good_q = _q_unit(quantity_received_good)
    salvage_q = _q_unit(quantity_salvage)
    spoilage_q = _q_unit(quantity_spoilage)

    if good_q < 0 or salvage_q < 0 or spoilage_q < 0:
        raise ValidationError("Received, salvage, and spoilage quantities cannot be negative.")

    if _q_unit(good_q + salvage_q + spoilage_q) != transfer.quantity_dispatched:
        raise ValidationError(
            f"Quantities must sum to dispatched quantity ({transfer.quantity_dispatched})."
        )

    if good_q > 0:
        _update_finished_stock_weighted_avg(
            location=transfer.to_location,
            product_sku=transfer.product_sku,
            added_qty=good_q,
            added_unit_cogs=transfer.unit_cost_snapshot,
        )

    if salvage_q > 0:
        if salvage_sku is None:
            raise ValidationError(
                {"salvage_sku": "A salvage_sku is required whenever quantity_salvage is greater than zero."}
            )
        converted_qty, converted_cost = convert_sku_to_salvage_units(
            source_sku=transfer.product_sku,
            source_qty=salvage_q,
            source_unit_cost=transfer.unit_cost_snapshot,
            salvage_sku=salvage_sku,
        )
        _update_finished_stock_weighted_avg(
            location=transfer.to_location,
            product_sku=salvage_sku,
            added_qty=converted_qty,
            added_unit_cogs=converted_cost,
        )

    transfer.quantity_received_good = good_q
    transfer.quantity_salvage = salvage_q
    transfer.quantity_spoilage = spoilage_q
    transfer.status = StockTransfer.Status.RECEIVED
    transfer.received_by = received_by
    transfer.received_at = timezone.now()
    if notes:
        transfer.notes = f"{transfer.notes}\n{notes}".strip()
    transfer.save(
        update_fields=[
            "quantity_received_good",
            "quantity_salvage",
            "quantity_spoilage",
            "status",
            "received_by",
            "received_at",
            "notes",
            "updated_at",
        ]
    )
    return transfer


@transaction.atomic
def create_stock_adjustment(
    *,
    location: Location,
    product_sku: ProductSKU,
    quantity_delta: Decimal,
    reason_code: str,
    notes: str,
    created_by: User,
    approved_by: User,
) -> StockAdjustment:
    """Admin-approved StockAdjustment with mandatory reason code and notes."""
    if not (approved_by.is_superuser or approved_by.role == User.Role.ADMIN):
        raise PermissionDenied("Only Admin users can approve stock adjustments.")

    if not notes or not notes.strip():
        raise ValidationError({"notes": "A reason note is mandatory for stock adjustments."})

    delta = _q_unit(quantity_delta)
    if delta == 0:
        raise ValidationError({"quantity_delta": "Adjustment delta cannot be zero."})

    stock, _ = FinishedStock.objects.select_for_update().get_or_create(
        location=location,
        product_sku=product_sku,
        defaults={
            "quantity_on_hand": Decimal("0.0000"),
            "weighted_avg_cogs": Decimal("0.0000"),
        },
    )

    new_qty = _q_unit(stock.quantity_on_hand + delta)
    if new_qty < 0:
        raise ValidationError(
            f"Adjustment would result in negative stock ({new_qty}) for {product_sku.sku_code} at {location.name}."
        )

    stock.quantity_on_hand = new_qty
    stock.save(update_fields=["quantity_on_hand", "updated_at"])

    return StockAdjustment.objects.create(
        location=location,
        product_sku=product_sku,
        quantity_delta=delta,
        unit_cost_snapshot=stock.weighted_avg_cogs,
        reason_code=reason_code,
        notes=notes.strip(),
        created_by=created_by,
        approved_by=approved_by,
        approved_at=timezone.now(),
    )
