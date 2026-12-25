from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.core import FarmSettings, User
from app.models.livestock import (
    Bird,
    Flock,
    LayingStatusEvent,
    PopulationLedger,
    Shed,
)
from app.services.audit import ensure_unique_event, get_farm_settings, log_audit, resolve_event_id

INFLOW_EVENTS = {"opening", "purchase", "hatch", "transfer_in", "adjustment_in"}
OUTFLOW_EVENTS = {"transfer_out", "death", "sale", "adjustment_out"}


def classify_age_class(
    hatch_date: Optional[date],
    age_class_override: Optional[str],
    settings: FarmSettings,
    as_of_date: Optional[date] = None,
) -> str:
    """Mutually exclusive age class classification: chick | grower | adult."""
    if age_class_override in ("chick", "grower", "adult"):
        return age_class_override
    if hatch_date is None:
        return "adult"
    ref = as_of_date or date.today()
    age_days = max(0, (ref - hatch_date).days)
    if age_days <= settings.chick_max_days:
        return "chick"
    if age_days <= settings.grower_max_days:
        return "grower"
    return "adult"


def get_live_birds_total(db: Session, as_of_date: Optional[date] = None) -> int:
    q = db.query(func.coalesce(func.sum(PopulationLedger.quantity_delta), 0))
    if as_of_date is not None:
        q = q.filter(PopulationLedger.event_date <= as_of_date)
    return int(q.scalar() or 0)


def get_flock_balance(db: Session, flock_id: int, as_of_date: Optional[date] = None) -> int:
    q = db.query(func.coalesce(func.sum(PopulationLedger.quantity_delta), 0)).filter(
        PopulationLedger.flock_id == flock_id
    )
    if as_of_date is not None:
        q = q.filter(PopulationLedger.event_date <= as_of_date)
    return int(q.scalar() or 0)


def get_shed_occupancy(db: Session, shed_id: int, as_of_date: Optional[date] = None) -> int:
    q = db.query(func.coalesce(func.sum(PopulationLedger.quantity_delta), 0)).filter(
        PopulationLedger.shed_id == shed_id
    )
    if as_of_date is not None:
        q = q.filter(PopulationLedger.event_date <= as_of_date)
    return int(q.scalar() or 0)


def get_flock_shed_balance(
    db: Session, flock_id: int, shed_id: int, as_of_date: Optional[date] = None
) -> int:
    q = db.query(func.coalesce(func.sum(PopulationLedger.quantity_delta), 0)).filter(
        PopulationLedger.flock_id == flock_id,
        PopulationLedger.shed_id == shed_id,
    )
    if as_of_date is not None:
        q = q.filter(PopulationLedger.event_date <= as_of_date)
    return int(q.scalar() or 0)


def get_flock_shed_breakdown(db: Session, flock_id: int, as_of_date: Optional[date] = None) -> list[dict]:
    q = (
        db.query(
            Shed.id,
            Shed.name,
            Shed.code,
            func.coalesce(func.sum(PopulationLedger.quantity_delta), 0).label("count"),
        )
        .join(PopulationLedger, PopulationLedger.shed_id == Shed.id)
        .filter(PopulationLedger.flock_id == flock_id)
    )
    if as_of_date is not None:
        q = q.filter(PopulationLedger.event_date <= as_of_date)
    rows = q.group_by(Shed.id, Shed.name, Shed.code).having(
        func.coalesce(func.sum(PopulationLedger.quantity_delta), 0) > 0
    ).all()
    return [
        {"shed_id": r.id, "shed_name": r.name, "shed_code": r.code, "live_birds": int(r.count)}
        for r in rows
    ]


def get_latest_laying_status(
    db: Session, flock_id: int, as_of_date: Optional[date] = None
) -> tuple[int, int, str]:
    """
    Returns (eligible_hens, laying_hens, status) based strictly on dated LayingStatusEvent rows.
    Never equates all adult birds with laying hens.
    """
    ref = as_of_date or date.today()
    ev = (
        db.query(LayingStatusEvent)
        .filter(
            LayingStatusEvent.flock_id == flock_id,
            LayingStatusEvent.effective_date <= ref,
        )
        .order_by(LayingStatusEvent.effective_date.desc(), LayingStatusEvent.id.desc())
        .first()
    )
    if not ev:
        return (0, 0, "not_laying")
    live = get_flock_balance(db, flock_id, ref)
    eligible = min(ev.eligible_hens, max(0, live))
    laying = min(ev.laying_hens, eligible)
    return (eligible, laying, ev.status)


def record_population_event(
    db: Session,
    *,
    event_date: date,
    event_type: str,
    flock_id: int,
    shed_id: int,
    quantity: int,
    event_id: Optional[str] = None,
    bird_id: Optional[int] = None,
    reference_type: Optional[str] = None,
    reference_id: Optional[str] = None,
    transfer_pair_id: Optional[str] = None,
    notes: str = "",
    user: Optional[User] = None,
    ip_address: Optional[str] = None,
) -> PopulationLedger:
    if quantity <= 0:
        raise HTTPException(status_code=400, detail="Quantity must be greater than zero.")

    ev_id = resolve_event_id(event_id)
    ensure_unique_event(db, PopulationLedger, ev_id, "population event")

    flock = db.get(Flock, flock_id)
    if not flock:
        raise HTTPException(status_code=404, detail=f"Flock {flock_id} not found.")
    shed = db.get(Shed, shed_id)
    if not shed:
        raise HTTPException(status_code=404, detail=f"Shed {shed_id} not found.")
    if bird_id is not None:
        bird = db.get(Bird, bird_id)
        if not bird:
            raise HTTPException(status_code=404, detail=f"Bird {bird_id} not found.")

    if event_type in INFLOW_EVENTS:
        delta = quantity
    elif event_type in OUTFLOW_EVENTS:
        delta = -quantity
        available = get_flock_shed_balance(db, flock_id, shed_id)
        if available < quantity:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Insufficient live birds in shed '{shed.name}' for flock '{flock.name}'. "
                    f"Available: {available}, requested outflow: {quantity}."
                ),
            )
    else:
        raise HTTPException(status_code=400, detail=f"Unsupported population event type: {event_type}")

    entry = PopulationLedger(
        event_id=ev_id,
        event_date=event_date,
        event_type=event_type,
        flock_id=flock_id,
        bird_id=bird_id,
        shed_id=shed_id,
        quantity=quantity,
        quantity_delta=delta,
        reference_type=reference_type,
        reference_id=reference_id,
        transfer_pair_id=transfer_pair_id,
        notes=notes,
        created_by=user.id if user else None,
    )
    db.add(entry)
    db.flush()

    if bird_id is not None:
        bird = db.get(Bird, bird_id)
        if bird:
            if event_type == "death":
                bird.status = "dead"
            elif event_type == "sale":
                bird.status = "sold"
            elif event_type == "transfer_in":
                bird.shed_id = shed_id

    # Update flock status hint if completely emptied by sales/deaths
    if event_type in ("death", "sale", "adjustment_out"):
        new_flock_bal = get_flock_balance(db, flock_id)
        if new_flock_bal == 0 and event_type == "sale":
            flock.status = "sold"

    log_audit(
        db,
        action=f"population.{event_type}",
        entity_type="population_ledger",
        entity_id=entry.id,
        user=user,
        details={
            "event_id": ev_id,
            "flock_id": flock_id,
            "shed_id": shed_id,
            "quantity_delta": delta,
            "event_date": str(event_date),
        },
        ip_address=ip_address,
    )
    return entry


def record_shed_transfer(
    db: Session,
    *,
    event_date: date,
    flock_id: int,
    from_shed_id: int,
    to_shed_id: int,
    quantity: int,
    event_id: Optional[str] = None,
    bird_id: Optional[int] = None,
    notes: str = "",
    user: Optional[User] = None,
    ip_address: Optional[str] = None,
) -> tuple[PopulationLedger, PopulationLedger]:
    if from_shed_id == to_shed_id:
        raise HTTPException(status_code=400, detail="Source and destination sheds must differ.")
    pair_id = resolve_event_id(event_id)
    out_ev_id = f"{pair_id}:out"
    in_ev_id = f"{pair_id}:in"
    ensure_unique_event(db, PopulationLedger, out_ev_id, "shed transfer")
    ensure_unique_event(db, PopulationLedger, in_ev_id, "shed transfer")

    out_entry = record_population_event(
        db,
        event_date=event_date,
        event_type="transfer_out",
        flock_id=flock_id,
        shed_id=from_shed_id,
        quantity=quantity,
        event_id=out_ev_id,
        bird_id=bird_id,
        reference_type="shed_transfer",
        reference_id=pair_id,
        transfer_pair_id=pair_id,
        notes=notes,
        user=user,
        ip_address=ip_address,
    )
    in_entry = record_population_event(
        db,
        event_date=event_date,
        event_type="transfer_in",
        flock_id=flock_id,
        shed_id=to_shed_id,
        quantity=quantity,
        event_id=in_ev_id,
        bird_id=bird_id,
        reference_type="shed_transfer",
        reference_id=pair_id,
        transfer_pair_id=pair_id,
        notes=notes,
        user=user,
        ip_address=ip_address,
    )
    return out_entry, in_entry


def get_population_by_age_class(db: Session, as_of_date: Optional[date] = None) -> dict[str, int]:
    settings = get_farm_settings(db)
    ref = as_of_date or date.today()
    rows = (
        db.query(
            Flock.id,
            Flock.hatch_date,
            Flock.age_class_override,
            func.coalesce(func.sum(PopulationLedger.quantity_delta), 0).label("bal"),
        )
        .join(PopulationLedger, PopulationLedger.flock_id == Flock.id)
        .filter(PopulationLedger.event_date <= ref)
        .group_by(Flock.id, Flock.hatch_date, Flock.age_class_override)
        .all()
    )
    counts = {"chick": 0, "grower": 0, "adult": 0}
    for r in rows:
        bal = int(r.bal or 0)
        if bal > 0:
            cls = classify_age_class(r.hatch_date, r.age_class_override, settings, ref)
            counts[cls] += bal
    return counts
