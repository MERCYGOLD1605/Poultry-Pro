from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.core import User
from app.models.livestock import Flock, Shed
from app.models.production import EggCollection, EggInventoryLedger
from app.services.audit import ensure_unique_event, log_audit, resolve_event_id
from app.services.population import get_latest_laying_status

EGG_INFLOW_EVENTS = {"opening", "collection_usable", "adjustment_in"}
EGG_OUTFLOW_EVENTS = {"adjustment_out", "sale", "hatchery_set", "spoilage", "breakage", "other_removal"}


def get_available_eggs(db: Session, as_of_date: Optional[date] = None) -> int:
    q = db.query(func.coalesce(func.sum(EggInventoryLedger.quantity_delta), 0))
    if as_of_date is not None:
        q = q.filter(EggInventoryLedger.event_date <= as_of_date)
    return int(q.scalar() or 0)


def compute_hen_day_pct(eggs_collected: int, live_laying_hens: int) -> Optional[float]:
    """BRD §6: Hen-day % = eggs collected on day / live laying hens on day * 100; N/A if denom=0."""
    if live_laying_hens <= 0:
        return None
    return round((eggs_collected / live_laying_hens) * 100.0, 2)


def record_egg_inventory_event(
    db: Session,
    *,
    event_date: date,
    event_type: str,
    quantity: int,
    event_id: Optional[str] = None,
    flock_id: Optional[int] = None,
    reference_type: Optional[str] = None,
    reference_id: Optional[str] = None,
    notes: str = "",
    user: Optional[User] = None,
    ip_address: Optional[str] = None,
) -> EggInventoryLedger:
    if quantity < 0 or (event_type != "collection_rejected" and quantity == 0):
        raise HTTPException(status_code=400, detail="Quantity must be greater than zero.")

    ev_id = resolve_event_id(event_id)
    ensure_unique_event(db, EggInventoryLedger, ev_id, "egg inventory event")

    if event_type == "collection_rejected":
        delta = 0
    elif event_type in EGG_INFLOW_EVENTS:
        delta = quantity
    elif event_type in EGG_OUTFLOW_EVENTS:
        delta = -quantity
        available = get_available_eggs(db)
        if available < quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Insufficient usable egg stock. Available: {available}, requested: {quantity}.",
            )
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported egg inventory event type: {event_type}")

    entry = EggInventoryLedger(
        event_id=ev_id,
        event_date=event_date,
        event_type=event_type,
        quantity=quantity,
        quantity_delta=delta,
        flock_id=flock_id,
        reference_type=reference_type,
        reference_id=reference_id,
        notes=notes,
        created_by=user.id if user else None,
    )
    db.add(entry)
    db.flush()

    log_audit(
        db,
        action=f"eggs.{event_type}",
        entity_type="egg_inventory_ledger",
        entity_id=entry.id,
        user=user,
        details={"event_id": ev_id, "quantity": quantity, "delta": delta, "event_date": str(event_date)},
        ip_address=ip_address,
    )
    return entry


def record_egg_collection(
    db: Session,
    *,
    collection_date: date,
    flock_id: int,
    shed_id: int,
    morning_qty: int,
    afternoon_qty: int,
    evening_qty: int,
    good_qty: int,
    small_qty: int,
    cracked_qty: int,
    dirty_qty: int,
    rejected_qty: int,
    event_id: Optional[str] = None,
    notes: str = "",
    user: Optional[User] = None,
    ip_address: Optional[str] = None,
) -> EggCollection:
    ev_id = resolve_event_id(event_id)
    ensure_unique_event(db, EggCollection, ev_id, "egg collection")

    if not db.get(Flock, flock_id):
        raise HTTPException(status_code=404, detail=f"Flock {flock_id} not found.")
    if not db.get(Shed, shed_id):
        raise HTTPException(status_code=404, detail=f"Shed {shed_id} not found.")

    total_qty = morning_qty + afternoon_qty + evening_qty
    quality_total = good_qty + small_qty + cracked_qty + dirty_qty + rejected_qty
    if total_qty <= 0:
        raise HTTPException(status_code=400, detail="Total eggs collected must be greater than zero.")
    if total_qty != quality_total:
        raise HTTPException(
            status_code=422,
            detail=f"Quality total ({quality_total}) must equal shift total ({total_qty}).",
        )
    usable_qty = good_qty + small_qty + cracked_qty + dirty_qty

    col = EggCollection(
        event_id=ev_id,
        collection_date=collection_date,
        flock_id=flock_id,
        shed_id=shed_id,
        morning_qty=morning_qty,
        afternoon_qty=afternoon_qty,
        evening_qty=evening_qty,
        total_qty=total_qty,
        good_qty=good_qty,
        small_qty=small_qty,
        cracked_qty=cracked_qty,
        dirty_qty=dirty_qty,
        rejected_qty=rejected_qty,
        usable_qty=usable_qty,
        notes=notes,
        created_by=user.id if user else None,
    )
    db.add(col)
    db.flush()

    if usable_qty > 0:
        record_egg_inventory_event(
            db,
            event_date=collection_date,
            event_type="collection_usable",
            quantity=usable_qty,
            event_id=f"{ev_id}:usable",
            flock_id=flock_id,
            reference_type="egg_collection",
            reference_id=str(col.id),
            notes=f"Usable eggs from collection #{col.id}",
            user=user,
            ip_address=ip_address,
        )
    if rejected_qty > 0:
        record_egg_inventory_event(
            db,
            event_date=collection_date,
            event_type="collection_rejected",
            quantity=rejected_qty,
            event_id=f"{ev_id}:rejected",
            flock_id=flock_id,
            reference_type="egg_collection",
            reference_id=str(col.id),
            notes=f"Rejected eggs from collection #{col.id} (not added to available stock)",
            user=user,
            ip_address=ip_address,
        )

    log_audit(
        db,
        action="egg_collection.create",
        entity_type="egg_collection",
        entity_id=col.id,
        user=user,
        details={"total_qty": total_qty, "usable_qty": usable_qty, "rejected_qty": rejected_qty},
        ip_address=ip_address,
    )
    return col


def get_egg_inventory_summary(db: Session) -> dict[str, int]:
    rows = (
        db.query(
            EggInventoryLedger.event_type,
            func.coalesce(func.sum(EggInventoryLedger.quantity), 0).label("qty"),
        )
        .group_by(EggInventoryLedger.event_type)
        .all()
    )
    by_type = {r.event_type: int(r.qty or 0) for r in rows}
    available = get_available_eggs(db)
    return {
        "available_eggs": available,
        "total_opening": by_type.get("opening", 0),
        "total_collected_usable": by_type.get("collection_usable", 0),
        "total_collected_rejected": by_type.get("collection_rejected", 0),
        "total_positive_adjustments": by_type.get("adjustment_in", 0),
        "total_sold": by_type.get("sale", 0),
        "total_hatchery_set": by_type.get("hatchery_set", 0),
        "total_other_removals": (
            by_type.get("adjustment_out", 0)
            + by_type.get("spoilage", 0)
            + by_type.get("breakage", 0)
            + by_type.get("other_removal", 0)
        ),
    }


def enrich_collection_row(db: Session, c: EggCollection, flock_name: str, shed_name: str) -> dict:
    _, laying_hens, _ = get_latest_laying_status(db, c.flock_id, c.collection_date)
    return {
        "id": c.id,
        "event_id": c.event_id,
        "collection_date": c.collection_date,
        "flock_id": c.flock_id,
        "flock_name": flock_name,
        "shed_id": c.shed_id,
        "shed_name": shed_name,
        "morning_qty": c.morning_qty,
        "afternoon_qty": c.afternoon_qty,
        "evening_qty": c.evening_qty,
        "total_qty": c.total_qty,
        "good_qty": c.good_qty,
        "small_qty": c.small_qty,
        "cracked_qty": c.cracked_qty,
        "dirty_qty": c.dirty_qty,
        "rejected_qty": c.rejected_qty,
        "usable_qty": c.usable_qty,
        "laying_hens_on_date": laying_hens,
        "hen_day_pct": compute_hen_day_pct(c.total_qty, laying_hens),
        "notes": c.notes,
        "created_at": c.created_at,
    }
