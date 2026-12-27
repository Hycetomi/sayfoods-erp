"""Atomic service functions for Order confirmation, Returns, Voids, and Auto-FIFO Payment Verification."""

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from core.models import Location, Notification, User
from inventory.models import BranchSKUConfig, FinishedStock, ProductSKU
from operations.services import (
    _update_finished_stock_weighted_avg,
    convert_sku_to_salvage_units,
)
from sales.models import (
    Customer,
    CustomerPayment,
    CustomerReturn,
    Order,
    OrderItem,
    PaymentAllocation,
)

MONEY_QUANT = Decimal("0.01")
UNIT_QUANT = Decimal("0.0001")


def _q_money(val: Decimal) -> Decimal:
    return val.quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def _q_unit(val: Decimal) -> Decimal:
    return val.quantize(UNIT_QUANT, rounding=ROUND_HALF_UP)


def _is_admin(user: User) -> bool:
    return bool(user.is_superuser or user.role == User.Role.ADMIN)


def get_customer_outstanding_balance(customer: Customer) -> Decimal:
    """Compute customer's running ledger balance: Confirmed Orders - Confirmed Payments - Credit Notes/Refunds."""
    orders_total = (
        Order.objects.filter(customer=customer, status=Order.Status.CONFIRMED)
        .aggregate(total=Sum("total_amount"))["total"]
        or Decimal("0.00")
    )
    payments_total = (
        CustomerPayment.objects.filter(
            customer=customer, status=CustomerPayment.Status.CONFIRMED
        )
        .aggregate(total=Sum("amount"))["total"]
        or Decimal("0.00")
    )
    credits_total = (
        CustomerReturn.objects.filter(
            order__customer=customer,
            order__status=Order.Status.CONFIRMED,
            resolution__in=[
                CustomerReturn.Resolution.CREDIT_NOTE,
                CustomerReturn.Resolution.REFUND,
            ],
        )
        .aggregate(total=Sum("credit_amount"))["total"]
        or Decimal("0.00")
    )
    # Cash physically handed back on refunds stays on the ledger even if the order is later voided
    refunds_paid_out = (
        CustomerReturn.objects.filter(order__customer=customer)
        .aggregate(total=Sum("refund_paid_out"))["total"]
        or Decimal("0.00")
    )
    return _q_money(orders_total - payments_total - credits_total + refunds_paid_out)


def get_customer_ledger(customer: Customer) -> dict[str, Any]:
    """Build chronological running ledger (Orders = Debit, Confirmed Payments & Credit Notes = Credit)."""
    entries: list[dict[str, Any]] = []

    orders = Order.objects.filter(
        customer=customer, status=Order.Status.CONFIRMED
    ).select_related("location").order_by("created_at", "id")
    for order in orders:
        entries.append(
            {
                "id": str(order.id),
                "date": order.created_at.isoformat(),
                "entry_type": "ORDER",
                "reference": order.order_number,
                "description": f"{order.channel} Order ({order.location.name}) — {order.payment_status}",
                "debit": order.total_amount,
                "credit": Decimal("0.00"),
                "status": order.payment_status,
            }
        )

    payments = CustomerPayment.objects.filter(
        customer=customer, status=CustomerPayment.Status.CONFIRMED
    ).select_related("location").order_by("verified_at", "created_at", "id")
    for pay in payments:
        ts = pay.verified_at or pay.created_at
        entries.append(
            {
                "id": str(pay.id),
                "date": ts.isoformat(),
                "entry_type": "PAYMENT",
                "reference": pay.bank_reference or pay.payment_method,
                "description": f"{pay.get_payment_method_display()} ({pay.location.name})",
                "debit": Decimal("0.00"),
                "credit": pay.amount,
                "status": pay.status,
            }
        )

    returns = CustomerReturn.objects.filter(
        order__customer=customer,
        order__status=Order.Status.CONFIRMED,
        resolution__in=[
            CustomerReturn.Resolution.CREDIT_NOTE,
            CustomerReturn.Resolution.REFUND,
        ],
    ).select_related("order", "product_sku").order_by("created_at", "id")
    for ret in returns:
        entries.append(
            {
                "id": str(ret.id),
                "date": ret.created_at.isoformat(),
                "entry_type": ret.resolution,
                "reference": ret.order.order_number,
                "description": f"{ret.get_resolution_display()} — {ret.product_sku.name} ({ret.reason})",
                "debit": Decimal("0.00"),
                "credit": ret.credit_amount,
                "status": ret.resolution,
            }
        )

    payouts = CustomerReturn.objects.filter(
        order__customer=customer,
        refund_paid_out__gt=Decimal("0.00"),
    ).select_related("order").order_by("created_at", "id")
    for ret in payouts:
        entries.append(
            {
                "id": f"{ret.id}-payout",
                "date": ret.created_at.isoformat(),
                "entry_type": "REFUND_PAYOUT",
                "reference": ret.order.order_number,
                "description": "Refund paid out to customer",
                "debit": ret.refund_paid_out,
                "credit": Decimal("0.00"),
                "status": "PAID_OUT",
            }
        )

    entries.sort(key=lambda e: e["date"])

    running = Decimal("0.00")
    total_debits = Decimal("0.00")
    total_credits = Decimal("0.00")
    formatted_entries = []
    for e in entries:
        debit = _q_money(e["debit"])
        credit = _q_money(e["credit"])
        total_debits = _q_money(total_debits + debit)
        total_credits = _q_money(total_credits + credit)
        running = _q_money(running + debit - credit)
        formatted_entries.append(
            {
                "id": e["id"],
                "date": e["date"],
                "entry_type": e["entry_type"],
                "reference": e["reference"],
                "description": e["description"],
                "debit": str(debit),
                "credit": str(credit),
                "running_balance": str(running),
                "status": e["status"],
            }
        )

    unallocated_credit = (
        CustomerPayment.objects.filter(
            customer=customer,
            status=CustomerPayment.Status.CONFIRMED,
            unallocated_credit__gt=Decimal("0.00"),
        ).aggregate(total=Sum("unallocated_credit"))["total"]
        or Decimal("0.00")
    )

    return {
        "customer_id": str(customer.id),
        "customer_name": customer.name,
        "credit_limit": str(customer.credit_limit) if customer.credit_limit is not None else None,
        "total_invoiced": str(total_debits),
        "total_credited": str(total_credits),
        "outstanding_balance": str(running),
        "unallocated_credit": str(_q_money(unallocated_credit)),
        "entries": formatted_entries,
    }


def _release_order_allocations(
    order: Order, amount: Decimal, released_by: User
) -> list[tuple[CustomerPayment, Decimal]]:
    """
    Soft-reverse up to `amount` of a single order's active payment allocations (newest first).
    A partially released allocation is reversed and re-issued for the amount that stays on the order.
    Does not touch order.amount_allocated or the payments' unallocated_credit: callers decide.
    """
    remaining = _q_money(amount)
    released: list[tuple[CustomerPayment, Decimal]] = []
    if remaining <= 0:
        return released

    now = timezone.now()
    allocations = list(
        PaymentAllocation.objects.select_for_update()
        .select_related("payment")
        .filter(order=order, is_reversed=False)
        .order_by("-created_at", "-id")
    )
    for alloc in allocations:
        if remaining <= 0:
            break
        take = min(remaining, alloc.amount_allocated)
        alloc.is_reversed = True
        alloc.reversed_at = now
        alloc.reversed_by = released_by
        alloc.save(update_fields=["is_reversed", "reversed_at", "reversed_by", "updated_at"])
        kept = _q_money(alloc.amount_allocated - take)
        if kept > 0:
            PaymentAllocation.objects.create(
                payment=alloc.payment, order=order, amount_allocated=kept
            )
        payment = CustomerPayment.objects.select_for_update().get(id=alloc.payment.id)
        released.append((payment, take))
        remaining = _q_money(remaining - take)
    return released


def _allocate_payment_fifo(payment: CustomerPayment) -> list[PaymentAllocation]:
    """Allocate a confirmed payment's unallocated_credit to the customer's oldest unpaid/partial orders."""
    remaining = _q_money(payment.unallocated_credit)
    if remaining <= 0:
        return []

    unpaid_orders = list(
        Order.objects.select_for_update()
        .filter(
            customer=payment.customer,
            status=Order.Status.CONFIRMED,
            payment_status__in=[Order.PaymentStatus.UNPAID, Order.PaymentStatus.PARTIAL],
        )
        .order_by("created_at", "id")
    )

    allocations: list[PaymentAllocation] = []
    for order in unpaid_orders:
        if remaining <= 0:
            break
        order_due = _q_money(order.total_amount - order.amount_allocated)
        if order_due <= 0:
            continue

        alloc_amt = min(remaining, order_due)
        alloc = PaymentAllocation.objects.create(
            payment=payment,
            order=order,
            amount_allocated=alloc_amt,
        )
        allocations.append(alloc)

        order.amount_allocated = _q_money(order.amount_allocated + alloc_amt)
        if order.amount_allocated >= order.total_amount:
            order.payment_status = Order.PaymentStatus.PAID
        else:
            order.payment_status = Order.PaymentStatus.PARTIAL
        order.save(update_fields=["amount_allocated", "payment_status", "updated_at"])

        remaining = _q_money(remaining - alloc_amt)

    payment.unallocated_credit = remaining
    payment.save(update_fields=["unallocated_credit", "updated_at"])
    return allocations


@transaction.atomic
def create_and_confirm_order(
    *,
    order_number: str,
    location: Location,
    customer: Customer,
    channel: str,
    items: list[dict[str, Any]],
    created_by: User,
    override_credit_limit: bool = False,
    credit_override_by: User | None = None,
    notes: str = "",
) -> Order:
    """
    Confirm a B2B/B2C order atomically:
    - Enforces branch isolation for Branch Sales Reps
    - Validates SKU channel flags (allow_b2b / allow_b2c) and BranchSKUConfig
    - Locks FinishedStock at location and checks availability
    - Snapshots unit_price and unit_cogs on OrderItem
    - Enforces customer credit_limit (Admin override required if exceeded)
    - Deducts stock and auto-applies any existing unallocated customer credit
    """
    if (
        created_by.role == User.Role.BRANCH_SALES_REP
        and not created_by.is_superuser
        and (created_by.assigned_location is None or created_by.assigned_location.id != location.id)
    ):
        raise PermissionDenied("Branch Sales Reps can only create orders for their assigned branch.")

    if not items:
        raise ValidationError({"items": "An order must contain at least one line item."})

    # Lock customer row to serialize credit-limit checks
    locked_customer = Customer.objects.select_for_update().get(id=customer.id)

    sku_ids = sorted({str(i["product_sku_id"]) for i in items})
    skus_by_id = {str(s.id): s for s in ProductSKU.objects.filter(id__in=sku_ids, is_active=True)}
    if len(skus_by_id) != len(sku_ids):
        raise ValidationError({"items": "One or more SKUs were not found or are inactive."})

    # Check BranchSKUConfig rules
    branch_configs = {
        str(cfg.product_sku.id): cfg
        for cfg in BranchSKUConfig.objects.select_related("product_sku").filter(
            location=location, product_sku_id__in=sku_ids
        )
    }

    # Lock FinishedStock rows in deterministic order
    locked_stocks = {
        str(st.product_sku.id): st
        for st in FinishedStock.objects.select_for_update()
        .select_related("product_sku")
        .filter(location=location, product_sku_id__in=sku_ids)
        .order_by("product_sku_id")
    }

    line_plan = []
    total_amount = Decimal("0.00")

    for item in items:
        sku = skus_by_id[str(item["product_sku_id"])]
        qty = _q_unit(Decimal(str(item["quantity"])))
        if qty <= 0:
            raise ValidationError({"items": "Item quantity must be greater than zero."})

        if channel == Order.Channel.B2B and not sku.allow_b2b:
            raise ValidationError({"items": f"SKU {sku.sku_code} is not enabled for B2B sales."})
        if channel == Order.Channel.B2C and not sku.allow_b2c:
            raise ValidationError({"items": f"SKU {sku.sku_code} is not enabled for B2C sales."})

        cfg = branch_configs.get(str(sku.id))
        if cfg is not None and not cfg.is_enabled:
            raise ValidationError({"items": f"SKU {sku.sku_code} is disabled at {location.name}."})
        if not location.can_repackage and cfg is None:
            raise ValidationError({"items": f"SKU {sku.sku_code} is not enabled in BranchSKUConfig for {location.name}."})

        stock = locked_stocks.get(str(sku.id))
        if stock is None or stock.quantity_on_hand < qty:
            available = stock.quantity_on_hand if stock else Decimal("0.0000")
            raise ValidationError(
                {"items": f"Insufficient stock for {sku.sku_code} at {location.name} (available: {available})."}
            )

        default_price = sku.wholesale_price if channel == Order.Channel.B2B else sku.retail_price
        if "unit_price" in item and item["unit_price"] is not None:
            requested_price = _q_money(Decimal(str(item["unit_price"])))
            if requested_price != _q_money(default_price) and not _is_admin(created_by):
                raise PermissionDenied("Only Admin users can override catalog unit prices.")
            unit_price = requested_price
        else:
            unit_price = _q_money(default_price)
        line_total = _q_money(qty * unit_price)
        total_amount = _q_money(total_amount + line_total)
        line_plan.append((sku, stock, qty, unit_price, stock.weighted_avg_cogs, line_total))

    # Credit limit check
    credit_overridden = False
    override_user = None
    if locked_customer.credit_limit is not None:
        current_balance = get_customer_outstanding_balance(locked_customer)
        projected_balance = _q_money(current_balance + total_amount)
        if projected_balance > locked_customer.credit_limit:
            approver = credit_override_by or created_by
            if not (override_credit_limit and _is_admin(approver)):
                raise PermissionDenied(
                    f"Order exceeds credit limit ({locked_customer.credit_limit}). "
                    f"Projected balance: {projected_balance}. Admin override required."
                )
            credit_overridden = True
            override_user = approver

    # Deduct stock
    for _, stock, qty, _, _, _ in line_plan:
        stock.quantity_on_hand = _q_unit(stock.quantity_on_hand - qty)
        stock.save(update_fields=["quantity_on_hand", "updated_at"])

    # Create Order and OrderItems with immutable price/COGS snapshots
    order = Order.objects.create(
        order_number=order_number,
        location=location,
        customer=locked_customer,
        channel=channel,
        status=Order.Status.CONFIRMED,
        payment_status=Order.PaymentStatus.UNPAID,
        total_amount=total_amount,
        amount_allocated=Decimal("0.00"),
        credit_limit_overridden=credit_overridden,
        credit_override_by=override_user,
        created_by=created_by,
        notes=notes,
    )

    for sku, _, qty, unit_price, unit_cogs, line_total in line_plan:
        OrderItem.objects.create(
            order=order,
            product_sku=sku,
            quantity=qty,
            unit_price_snapshot=unit_price,
            unit_cogs_snapshot=unit_cogs,
            line_total=line_total,
        )

    # Auto-apply any existing unallocated credit from prior confirmed payments (FIFO)
    payments_with_credit = list(
        CustomerPayment.objects.select_for_update()
        .filter(
            customer=locked_customer,
            status=CustomerPayment.Status.CONFIRMED,
            unallocated_credit__gt=Decimal("0.00"),
        )
        .order_by("created_at", "id")
    )
    for payment in payments_with_credit:
        _allocate_payment_fifo(payment)

    order.refresh_from_db()
    return order


@transaction.atomic
def void_order(*, order_id, voided_by: User, void_reason: str) -> Order:
    """Admin-only order void: reverses stock deduction and frees any payment allocations back to customer credit."""
    if not _is_admin(voided_by):
        raise PermissionDenied("Only Admin users can void orders.")
    if not void_reason or not void_reason.strip():
        raise ValidationError({"void_reason": "A void reason is mandatory."})

    order = Order.objects.select_for_update().select_related("location", "customer").get(id=order_id)
    if order.status == Order.Status.VOIDED:
        raise ValidationError("Order is already voided.")

    # Restore only the units the customer still holds, at their original snapshotted COGS.
    # Returned units were already routed (restock / salvage / spoilage) when the return was logged,
    # while replacement units handed out on REPLACEMENT returns are with the customer too.
    returns = list(order.returns.all())
    for item in order.items.select_related("product_sku").all():
        returned_qty = sum(
            (r.quantity for r in returns if r.product_sku_id == item.product_sku_id),
            Decimal("0.0000"),
        )
        replaced_qty = sum(
            (
                r.quantity
                for r in returns
                if r.product_sku_id == item.product_sku_id
                and r.resolution == CustomerReturn.Resolution.REPLACEMENT
            ),
            Decimal("0.0000"),
        )
        restore_qty = _q_unit(item.quantity - returned_qty + replaced_qty)
        if restore_qty <= 0:
            continue
        _update_finished_stock_weighted_avg(
            location=order.location,
            product_sku=item.product_sku,
            added_qty=restore_qty,
            added_unit_cogs=item.unit_cogs_snapshot,
        )

    # Mark order VOIDED before reallocating freed payments so it is excluded from FIFO
    order.status = Order.Status.VOIDED
    order.amount_allocated = Decimal("0.00")
    order.payment_status = Order.PaymentStatus.UNPAID
    order.voided_by = voided_by
    order.void_reason = void_reason.strip()
    order.save(
        update_fields=[
            "status",
            "amount_allocated",
            "payment_status",
            "voided_by",
            "void_reason",
            "updated_at",
        ]
    )

    # Soft-reverse payment allocations back to their source payments (never hard-delete) and re-run FIFO
    now = timezone.now()
    allocations = list(
        PaymentAllocation.objects.select_for_update()
        .select_related("payment")
        .filter(order=order, is_reversed=False)
    )
    affected_payments = []
    for alloc in allocations:
        payment = CustomerPayment.objects.select_for_update().get(id=alloc.payment.id)
        payment.unallocated_credit = _q_money(payment.unallocated_credit + alloc.amount_allocated)
        payment.save(update_fields=["unallocated_credit", "updated_at"])
        affected_payments.append(payment)
        alloc.is_reversed = True
        alloc.reversed_at = now
        alloc.reversed_by = voided_by
        alloc.save(update_fields=["is_reversed", "reversed_at", "reversed_by", "updated_at"])

    for payment in affected_payments:
        _allocate_payment_fifo(payment)

    return order


@transaction.atomic
def record_customer_return(
    *,
    order_id,
    product_sku: ProductSKU,
    quantity: Decimal,
    reason: str,
    created_by: User,
    resolution: str = CustomerReturn.Resolution.REPLACEMENT,
    stock_disposition: str = CustomerReturn.StockDisposition.SPOILAGE,
    salvage_sku: ProductSKU | None = None,
    credit_amount: Decimal | None = None,
) -> CustomerReturn:
    """
    Record a customer return:
    - Default resolution is REPLACEMENT: customer ledger unchanged, deducts replacement stock, logs replacement COGS.
    - Optional CREDIT_NOTE / REFUND: reduces customer's running balance.
    - Returned goods routed to RESTOCK, SALVAGE, or SPOILAGE.
    """
    qty = _q_unit(quantity)
    if qty <= 0:
        raise ValidationError({"quantity": "Return quantity must be greater than zero."})
    if not reason or not reason.strip():
        raise ValidationError({"reason": "Return reason is required."})

    order = Order.objects.select_for_update().select_related("location").get(id=order_id)
    if (
        created_by.role == User.Role.BRANCH_SALES_REP
        and not created_by.is_superuser
        and (created_by.assigned_location is None or created_by.assigned_location.id != order.location.id)
    ):
        raise PermissionDenied("Branch Sales Reps can only log returns on orders from their assigned branch.")
    if order.status != Order.Status.CONFIRMED:
        raise ValidationError("Returns can only be logged against confirmed orders.")

    order_item = order.items.select_related("product_sku__base_material").filter(product_sku=product_sku).first()
    if order_item is None:
        raise ValidationError({"product_sku": "This SKU was not part of the specified order."})

    # Cap cumulative returned quantity to ordered quantity
    already_returned = (
        CustomerReturn.objects.filter(order=order, product_sku=product_sku)
        .aggregate(total=Sum("quantity"))["total"]
        or Decimal("0.0000")
    )
    max_returnable = _q_unit(order_item.quantity - already_returned)
    if qty > max_returnable:
        raise ValidationError(
            {
                "quantity": (
                    f"Return quantity ({qty}) exceeds remaining returnable quantity ({max_returnable}) "
                    f"for {product_sku.sku_code} on {order.order_number}."
                )
            }
        )

    # Route returned physical stock
    if stock_disposition == CustomerReturn.StockDisposition.RESTOCK:
        _update_finished_stock_weighted_avg(
            location=order.location,
            product_sku=product_sku,
            added_qty=qty,
            added_unit_cogs=order_item.unit_cogs_snapshot,
        )
    elif stock_disposition == CustomerReturn.StockDisposition.SALVAGE:
        if salvage_sku is None:
            raise ValidationError(
                {"salvage_sku": "A salvage_sku is required when stock_disposition is SALVAGE."}
            )
        converted_qty, converted_cost = convert_sku_to_salvage_units(
            source_sku=order_item.product_sku,
            source_qty=qty,
            source_unit_cost=order_item.unit_cogs_snapshot,
            salvage_sku=salvage_sku,
        )
        _update_finished_stock_weighted_avg(
            location=order.location,
            product_sku=salvage_sku,
            added_qty=converted_qty,
            added_unit_cogs=converted_cost,
        )

    replacement_cogs = Decimal("0.00")
    final_credit = Decimal("0.00")
    refund_paid_out = Decimal("0.00")
    freed_payments: list[CustomerPayment] = []

    if resolution == CustomerReturn.Resolution.REPLACEMENT:
        try:
            stock = FinishedStock.objects.select_for_update().get(
                location=order.location,
                product_sku=product_sku,
            )
        except FinishedStock.DoesNotExist:
            raise ValidationError("No stock available at branch to fulfill replacement.")
        if stock.quantity_on_hand < qty:
            raise ValidationError(
                f"Insufficient stock for replacement (available: {stock.quantity_on_hand}, needed: {qty})."
            )
        stock.quantity_on_hand = _q_unit(stock.quantity_on_hand - qty)
        stock.save(update_fields=["quantity_on_hand", "updated_at"])
        replacement_cogs = _q_money(qty * stock.weighted_avg_cogs)
    else:
        max_credit = _q_money(qty * order_item.unit_price_snapshot)
        final_credit = _q_money(credit_amount) if credit_amount is not None else max_credit
        if final_credit > max_credit:
            raise ValidationError(
                {"credit_amount": f"Credit amount ({final_credit}) cannot exceed returned value ({max_credit})."}
            )
        # The credit settles the order's unpaid part first, so Order status & Running Ledger stay in sync
        order_due = _q_money(order.total_amount - order.amount_allocated)
        applied_to_order = min(final_credit, max(Decimal("0.00"), order_due))
        if applied_to_order > 0:
            order.amount_allocated = _q_money(order.amount_allocated + applied_to_order)
            order.payment_status = (
                Order.PaymentStatus.PAID
                if order.amount_allocated >= order.total_amount
                else Order.PaymentStatus.PARTIAL
            )
            order.save(update_fields=["amount_allocated", "payment_status", "updated_at"])

        # Any credit beyond the unpaid part covers money the customer already paid on this order:
        # release that much of the payment allocations (the credit now covers it instead).
        excess = _q_money(final_credit - applied_to_order)
        if excess > 0:
            released = _release_order_allocations(order, excess, created_by)
            released_total = _q_money(sum((amt for _, amt in released), Decimal("0.00")))
            if resolution == CustomerReturn.Resolution.CREDIT_NOTE:
                # Freed money becomes stored customer credit, usable by FIFO on other/future orders
                for payment, amt in released:
                    payment.unallocated_credit = _q_money(payment.unallocated_credit + amt)
                    payment.save(update_fields=["unallocated_credit", "updated_at"])
                    freed_payments.append(payment)
            else:
                # REFUND: the freed money is handed back to the customer in cash
                refund_paid_out = released_total

    customer_return = CustomerReturn.objects.create(
        order=order,
        product_sku=product_sku,
        quantity=qty,
        resolution=resolution,
        stock_disposition=stock_disposition,
        replacement_cogs=replacement_cogs,
        credit_amount=final_credit,
        refund_paid_out=refund_paid_out,
        reason=reason.strip(),
        created_by=created_by,
    )

    for payment in freed_payments:
        _allocate_payment_fifo(payment)

    return customer_return


@transaction.atomic
def log_customer_payment(
    *,
    customer: Customer,
    location: Location,
    amount: Decimal,
    payment_method: str,
    logged_by: User,
    bank_reference: str = "",
    sender_name: str = "",
    receipt_url: str = "",
) -> CustomerPayment:
    """
    Anti-theft payment logging:
    - Cash is strictly restricted to Admin override.
    - Bank Transfer / POS require bank_reference, sender_name, and receipt_url.
    - Starts as PENDING and triggers Admin notifications.
    """
    amt = _q_money(amount)
    if amt <= 0:
        raise ValidationError({"amount": "Payment amount must be greater than zero."})

    if (
        logged_by.role == User.Role.BRANCH_SALES_REP
        and not logged_by.is_superuser
        and (logged_by.assigned_location is None or logged_by.assigned_location.id != location.id)
    ):
        raise PermissionDenied("Branch Sales Reps can only log payments for their assigned branch.")

    if payment_method == CustomerPayment.PaymentMethod.CASH:
        if not _is_admin(logged_by):
            raise PermissionDenied("Cash payments are restricted to Admin override only.")
    else:
        missing = {}
        if not bank_reference.strip():
            missing["bank_reference"] = "Bank reference is required."
        if not sender_name.strip():
            missing["sender_name"] = "Sender name is required."
        if not receipt_url.strip():
            missing["receipt_url"] = "Receipt upload URL is required."
        if missing:
            raise ValidationError(missing)

    payment = CustomerPayment.objects.create(
        customer=customer,
        location=location,
        amount=amt,
        unallocated_credit=amt,
        payment_method=payment_method,
        bank_reference=bank_reference.strip(),
        sender_name=sender_name.strip(),
        receipt_url=receipt_url.strip(),
        status=CustomerPayment.Status.PENDING,
        logged_by=logged_by,
    )

    admins = list(User.objects.filter(role=User.Role.ADMIN, is_active=True))
    for admin_user in admins:
        Notification.objects.create(
            recipient=admin_user,
            notification_type=Notification.NotificationType.PENDING_TRANSFER,
            title="Pending Transfer Verification",
            message=(
                f"{logged_by.username} logged {payment.get_payment_method_display()} of "
                f"{amt} for {customer.name} (Ref: {payment.bank_reference or 'N/A'})."
            ),
            reference_id=payment.id,
        )

    return payment


@transaction.atomic
def verify_customer_payment(
    *,
    payment_id,
    action: str,
    verified_by: User,
    rejection_reason: str = "",
) -> CustomerPayment:
    """
    Admin bank verification + Auto-FIFO allocation:
    - CONFIRM: Marks payment CONFIRMED and settles customer's oldest unpaid/partial invoices first,
      storing any overpayment in unallocated_credit.
    - REJECT: Marks payment REJECTED with mandatory rejection_reason.
    """
    if not _is_admin(verified_by):
        raise PermissionDenied("Only Admin users can verify or reject customer payments.")

    payment = CustomerPayment.objects.select_for_update().select_related("customer").get(id=payment_id)
    if payment.status != CustomerPayment.Status.PENDING:
        raise ValidationError(f"Payment cannot be verified because its status is {payment.status}.")

    action_upper = action.upper()
    if action_upper == "REJECT":
        if not rejection_reason or not rejection_reason.strip():
            raise ValidationError({"rejection_reason": "Rejection reason is mandatory."})
        payment.status = CustomerPayment.Status.REJECTED
        payment.unallocated_credit = Decimal("0.00")
        payment.verified_by = verified_by
        payment.verified_at = timezone.now()
        payment.rejection_reason = rejection_reason.strip()
        payment.save(
            update_fields=[
                "status",
                "unallocated_credit",
                "verified_by",
                "verified_at",
                "rejection_reason",
                "updated_at",
            ]
        )
        return payment

    if action_upper != "CONFIRM":
        raise ValidationError({"action": "Action must be CONFIRM or REJECT."})

    payment.status = CustomerPayment.Status.CONFIRMED
    payment.verified_by = verified_by
    payment.verified_at = timezone.now()
    payment.save(update_fields=["status", "verified_by", "verified_at", "updated_at"])

    _allocate_payment_fifo(payment)
    payment.refresh_from_db()
    return payment


@transaction.atomic
def reverse_customer_payment(
    *,
    payment_id,
    reversed_by: User,
    reversal_reason: str,
) -> CustomerPayment:
    """Admin-only reversal of a CONFIRMED payment (e.g., bounced transfer or mis-confirmation)."""
    if not _is_admin(reversed_by):
        raise PermissionDenied("Only Admin users can reverse confirmed payments.")
    if not reversal_reason or not reversal_reason.strip():
        raise ValidationError({"reversal_reason": "A reversal reason is mandatory."})

    payment = CustomerPayment.objects.select_for_update().select_related("customer").get(id=payment_id)
    if payment.status != CustomerPayment.Status.CONFIRMED:
        raise ValidationError(f"Only CONFIRMED payments can be reversed (status={payment.status}).")

    now = timezone.now()
    allocations = list(
        PaymentAllocation.objects.select_for_update()
        .select_related("order")
        .filter(payment=payment, is_reversed=False)
    )
    for alloc in allocations:
        order = Order.objects.select_for_update().get(id=alloc.order.id)
        order.amount_allocated = max(
            Decimal("0.00"), _q_money(order.amount_allocated - alloc.amount_allocated)
        )
        if order.status == Order.Status.CONFIRMED:
            if order.amount_allocated <= 0:
                order.payment_status = Order.PaymentStatus.UNPAID
            elif order.amount_allocated < order.total_amount:
                order.payment_status = Order.PaymentStatus.PARTIAL
            else:
                order.payment_status = Order.PaymentStatus.PAID
        order.save(update_fields=["amount_allocated", "payment_status", "updated_at"])

        alloc.is_reversed = True
        alloc.reversed_at = now
        alloc.reversed_by = reversed_by
        alloc.save(update_fields=["is_reversed", "reversed_at", "reversed_by", "updated_at"])

    payment.status = CustomerPayment.Status.REVERSED
    payment.unallocated_credit = Decimal("0.00")
    payment.reversed_by = reversed_by
    payment.reversed_at = now
    payment.reversal_reason = reversal_reason.strip()
    payment.save(
        update_fields=[
            "status",
            "unallocated_credit",
            "reversed_by",
            "reversed_at",
            "reversal_reason",
            "updated_at",
        ]
    )
    return payment
