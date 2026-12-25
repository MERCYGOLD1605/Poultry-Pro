from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.core import User
from app.models.inventory_care import HatcheryBatch, MortalityEvent
from app.models.livestock import Flock, Shed
from app.services.audit import ensure_unique_event, log_audit, resolve_event_id
from app.services.eggs import record_egg_inventory_event
from app.services.population import record_population_event


def record_mortality(
    db: Session,
    *,
    event_date: date,
    flock_id: int,
    shed_id: int,
    quantity: int,
    cause: str = "unknown",
    cause_details: str = "",
    bird_id: Optional[int] = None,
    event_id: Optional[str] = None,
    user: Optional[User] = None,
    ip_address: Optional[str] = None,
) -> MortalityEvent:
    ev_id = resolve_event_id(event_id)
    ensure_unique_event(db, MortalityEvent, ev_id, "mortality event")

    ledger_entry = record_population_event(
        db,
        event_date=event_date,
        event_type="death",
        flock_id=flock_id,
        shed_id=shed_id,
        quantity=quantity,
        bird_id=bird_id,
        event_id=f"{ev_id}:pop",
        reference_type="mortality",
        reference_id=ev_id,
        notes=f"Cause: {cause}. {cause_details}".strip(),
        user=user,
        ip_address=ip_address,
    )

    mort = MortalityEvent(
        event_id=ev_id,
        event_date=event_date,
        flock_id=flock_id,
        bird_id=bird_id,
        shed_id=shed_id,
        quantity=quantity,
        cause=cause,
        cause_details=cause_details,
        ledger_id=ledger_entry.id,
        created_by=user.id if user else None,
    )
    db.add(mort)
    db.flush()

    ledger_entry.reference_id = str(mort.id)

    log_audit(
        db,
        action="mortality.create",
        entity_type="mortality_event",
        entity_id=mort.id,
        user=user,
        details={"flock_id": flock_id, "shed_id": shed_id, "quantity": quantity, "cause": cause},
        ip_address=ip_address,
    )
    return mort


def create_hatchery_batch(
    db: Session,
    *,
    batch_code: str,
    set_date: date,
    expected_hatch_date: date,
    eggs_set: int,
    source_flock_id: Optional[int] = None,
    breed_id: Optional[int] = None,
    deduct_from_egg_stock: bool = True,
    notes: str = "",
    event_id: Optional[str] = None,
    user: Optional[User] = None,
    ip_address: Optional[str] = None,
) -> HatcheryBatch:
    ev_id = resolve_event_id(event_id)
    ensure_unique_event(db, HatcheryBatch, ev_id, "hatchery batch")

    existing_code = db.query(HatcheryBatch.id).filter(HatcheryBatch.batch_code == batch_code).first()
    if existing_code:
        raise HTTPException(status_code=409, detail=f"Batch code '{batch_code}' already exists.")
    if expected_hatch_date < set_date:
        raise HTTPException(status_code=400, detail="Expected hatch date cannot precede set date.")

    batch = HatcheryBatch(
        event_id=ev_id,
        batch_code=batch_code,
        set_date=set_date,
        expected_hatch_date=expected_hatch_date,
        source_flock_id=source_flock_id,
        breed_id=breed_id,
        eggs_set=eggs_set,
        deduct_from_egg_stock=deduct_from_egg_stock,
        status="incubating",
        notes=notes,
        created_by=user.id if user else None,
    )
    db.add(batch)
    db.flush()

    if deduct_from_egg_stock:
        record_egg_inventory_event(
            db,
            event_date=set_date,
            event_type="hatchery_set",
            quantity=eggs_set,
            event_id=f"{ev_id}:eggs",
            flock_id=source_flock_id,
            reference_type="hatchery_batch",
            reference_id=str(batch.id),
            notes=f"Eggs set for incubation batch {batch_code}",
            user=user,
            ip_address=ip_address,
        )

    log_audit(
        db,
        action="hatchery.create",
        entity_type="hatchery_batch",
        entity_id=batch.id,
        user=user,
        details={"batch_code": batch_code, "eggs_set": eggs_set, "deducted": deduct_from_egg_stock},
        ip_address=ip_address,
    )
    return batch


def complete_hatchery_batch(
    db: Session,
    *,
    batch: HatcheryBatch,
    actual_hatch_date: date,
    fertile_eggs: int,
    hatched_chicks: int,
    unhatched_eggs: int,
    culled_chicks: int,
    destination_shed_id: Optional[int] = None,
    destination_flock_id: Optional[int] = None,
    new_flock_code: Optional[str] = None,
    new_flock_name: Optional[str] = None,
    notes: str = "",
    event_id: Optional[str] = None,
    user: Optional[User] = None,
    ip_address: Optional[str] = None,
) -> HatcheryBatch:
    if batch.status != "incubating":
        raise HTTPException(status_code=400, detail=f"Batch '{batch.batch_code}' is already {batch.status}.")
    if hatched_chicks > batch.eggs_set:
        raise HTTPException(status_code=400, detail="Hatched chicks cannot exceed eggs set.")
    if culled_chicks > hatched_chicks:
        raise HTTPException(status_code=400, detail="Culled chicks cannot exceed hatched chicks.")

    surviving_chicks = hatched_chicks - culled_chicks
    ev_id = resolve_event_id(event_id)

    target_flock_id = destination_flock_id
    if surviving_chicks > 0:
        if not destination_shed_id:
            raise HTTPException(
                status_code=400,
                detail="destination_shed_id is required to receive hatched chicks.",
            )
        if not db.get(Shed, destination_shed_id):
            raise HTTPException(status_code=404, detail="Destination shed not found.")

        if not target_flock_id:
            if not new_flock_code or not new_flock_name:
                new_flock_code = f"H-{batch.batch_code}"
                new_flock_name = f"Hatched Chicks ({batch.batch_code})"
            existing = db.query(Flock).filter(Flock.code == new_flock_code).first()
            if existing:
                raise HTTPException(status_code=409, detail=f"Flock code '{new_flock_code}' already exists.")
            new_flock = Flock(
                code=new_flock_code,
                name=new_flock_name,
                breed_id=batch.breed_id,
                primary_shed_id=destination_shed_id,
                hatch_date=actual_hatch_date,
                sex="mixed",
                purpose="layer",
                source="hatch",
                status="active",
                notes=f"Created from hatchery batch {batch.batch_code}",
            )
            db.add(new_flock)
            db.flush()
            target_flock_id = new_flock.id

        record_population_event(
            db,
            event_date=actual_hatch_date,
            event_type="hatch",
            flock_id=target_flock_id,
            shed_id=destination_shed_id,
            quantity=surviving_chicks,
            event_id=f"{ev_id}:hatch",
            reference_type="hatchery_batch",
            reference_id=str(batch.id),
            notes=f"Hatch outcome from batch {batch.batch_code} (hatched: {hatched_chicks}, culled: {culled_chicks})",
            user=user,
            ip_address=ip_address,
        )

    batch.actual_hatch_date = actual_hatch_date
    batch.fertile_eggs = fertile_eggs
    batch.hatched_chicks = hatched_chicks
    batch.unhatched_eggs = unhatched_eggs
    batch.culled_chicks = culled_chicks
    batch.destination_shed_id = destination_shed_id
    batch.destination_flock_id = target_flock_id
    batch.status = "hatched"
    if notes:
        batch.notes = f"{batch.notes}\n{notes}".strip() if batch.notes else notes

    db.flush()
    log_audit(
        db,
        action="hatchery.complete",
        entity_type="hatchery_batch",
        entity_id=batch.id,
        user=user,
        details={
            "batch_code": batch.batch_code,
            "hatched_chicks": hatched_chicks,
            "culled_chicks": culled_chicks,
            "surviving_chicks": surviving_chicks,
            "destination_flock_id": target_flock_id,
        },
        ip_address=ip_address,
    )
    return batch
