from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.commercial import Expense
from app.models.core import User
from app.models.inventory_care import FeedLedger, FeedProduct
from app.services.audit import ensure_unique_event, log_audit, resolve_event_id

FEED_INFLOW_EVENTS = {"opening", "purchase", "adjustment_in"}
FEED_OUTFLOW_EVENTS = {"consumption", "wastage", "adjustment_out"}


def get_feed_on_hand(db: Session, feed_product_id: int, as_of_date: Optional[date] = None) -> float:
    q = db.query(func.coalesce(func.sum(FeedLedger.quantity_delta), 0.0)).filter(
        FeedLedger.feed_product_id == feed_product_id
    )
    if as_of_date is not None:
        q = q.filter(FeedLedger.event_date <= as_of_date)
    return round(float(q.scalar() or 0.0), 4)


def record_feed_event(
    db: Session,
    *,
    feed_product_id: int,
    event_date: date,
    event_type: str,
    quantity: float,
    unit_cost: float = 0.0,
    flock_id: Optional[int] = None,
    shed_id: Optional[int] = None,
    supplier: str = "",
    record_expense: bool = False,
    payment_method: str = "cash",
    event_id: Optional[str] = None,
    notes: str = "",
    user: Optional[User] = None,
    ip_address: Optional[str] = None,
) -> FeedLedger:
    if quantity <= 0:
        raise HTTPException(status_code=400, detail="Feed quantity must be greater than zero.")

    ev_id = resolve_event_id(event_id)
    ensure_unique_event(db, FeedLedger, ev_id, "feed ledger event")

    product = db.get(FeedProduct, feed_product_id)
    if not product:
        raise HTTPException(status_code=404, detail=f"Feed product {feed_product_id} not found.")

    if event_type in FEED_INFLOW_EVENTS:
        delta = round(quantity, 4)
    elif event_type in FEED_OUTFLOW_EVENTS:
        delta = round(-quantity, 4)
        on_hand = get_feed_on_hand(db, feed_product_id)
        if on_hand + 1e-9 < quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Insufficient feed stock for '{product.name}'. "
                    f"On hand: {on_hand:g} {product.unit}, requested: {quantity:g} {product.unit}."
                ),
            )
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported feed event type: {event_type}")

    eff_cost = unit_cost if unit_cost > 0 else (product.unit_cost_default if event_type == "purchase" else 0.0)
    total_cost = round(quantity * eff_cost, 2)

    entry = FeedLedger(
        event_id=ev_id,
        event_date=event_date,
        feed_product_id=feed_product_id,
        event_type=event_type,
        quantity=round(quantity, 4),
        quantity_delta=delta,
        unit_cost=eff_cost,
        total_cost=total_cost,
        flock_id=flock_id,
        shed_id=shed_id,
        supplier=supplier or product.supplier,
        notes=notes,
        created_by=user.id if user else None,
    )
    db.add(entry)
    db.flush()

    # Link purchase to Expense with source_type/source_id to prevent double counting (FR-13)
    if record_expense and event_type == "purchase" and total_cost > 0:
        expense = Expense(
            event_id=f"{ev_id}:expense",
            expense_date=event_date,
            category="feed",
            description=f"Feed purchase: {product.name} ({quantity:g} {product.unit})",
            amount=total_cost,
            payment_method=payment_method,
            vendor=supplier or product.supplier,
            source_type="feed_purchase",
            source_id=str(entry.id),
            notes=notes,
            created_by=user.id if user else None,
        )
        db.add(expense)

    log_audit(
        db,
        action=f"feed.{event_type}",
        entity_type="feed_ledger",
        entity_id=entry.id,
        user=user,
        details={
            "feed_product": product.name,
            "quantity_delta": delta,
            "total_cost": total_cost,
            "record_expense": record_expense,
        },
        ip_address=ip_address,
    )
    return entry
