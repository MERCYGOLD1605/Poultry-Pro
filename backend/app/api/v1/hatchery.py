from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, get_current_user, get_db, require_roles
from app.models.core import User
from app.models.inventory_care import HatcheryBatch
from app.models.livestock import Flock
from app.schemas.inventory_care import (
    HatcheryBatchCreate,
    HatcheryBatchOut,
    HatcheryOutcomeCreate,
)
from app.services.audit import log_audit
from app.services.care import complete_hatchery_batch, create_hatchery_batch

router = APIRouter(prefix="/hatchery", tags=["Hatchery"])


def _enrich_batch(b: HatcheryBatch, flocks_map: dict) -> HatcheryBatchOut:
    hatch_rate = (
        round((b.hatched_chicks / b.eggs_set) * 100.0, 1)
        if b.status == "hatched" and b.eggs_set > 0
        else None
    )
    return HatcheryBatchOut(
        id=b.id,
        event_id=b.event_id,
        batch_code=b.batch_code,
        set_date=b.set_date,
        expected_hatch_date=b.expected_hatch_date,
        actual_hatch_date=b.actual_hatch_date,
        source_flock_id=b.source_flock_id,
        source_flock_name=flocks_map.get(b.source_flock_id) if b.source_flock_id else None,
        breed_id=b.breed_id,
        eggs_set=b.eggs_set,
        deduct_from_egg_stock=b.deduct_from_egg_stock,
        fertile_eggs=b.fertile_eggs,
        hatched_chicks=b.hatched_chicks,
        unhatched_eggs=b.unhatched_eggs,
        culled_chicks=b.culled_chicks,
        hatch_rate_pct=hatch_rate,
        status=b.status,
        destination_shed_id=b.destination_shed_id,
        destination_flock_id=b.destination_flock_id,
        notes=b.notes,
        created_at=b.created_at,
    )


@router.get("/batches", response_model=list[HatcheryBatchOut])
def list_batches(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    rows = db.query(HatcheryBatch).order_by(HatcheryBatch.set_date.desc(), HatcheryBatch.id.desc()).all()
    return [_enrich_batch(b, flocks_map) for b in rows]


@router.post("/batches", response_model=HatcheryBatchOut, status_code=status.HTTP_201_CREATED)
def add_batch(
    payload: HatcheryBatchCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    batch = create_hatchery_batch(
        db,
        batch_code=payload.batch_code.strip().upper(),
        set_date=payload.set_date,
        expected_hatch_date=payload.expected_hatch_date,
        eggs_set=payload.eggs_set,
        source_flock_id=payload.source_flock_id,
        breed_id=payload.breed_id,
        deduct_from_egg_stock=payload.deduct_from_egg_stock,
        notes=payload.notes,
        event_id=payload.event_id,
        user=user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(batch)
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    return _enrich_batch(batch, flocks_map)


@router.post("/batches/{batch_id}/complete", response_model=HatcheryBatchOut)
def complete_batch(
    batch_id: int,
    payload: HatcheryOutcomeCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    batch = db.get(HatcheryBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Hatchery batch not found.")
    batch = complete_hatchery_batch(
        db,
        batch=batch,
        actual_hatch_date=payload.actual_hatch_date,
        fertile_eggs=payload.fertile_eggs,
        hatched_chicks=payload.hatched_chicks,
        unhatched_eggs=payload.unhatched_eggs,
        culled_chicks=payload.culled_chicks,
        destination_shed_id=payload.destination_shed_id,
        destination_flock_id=payload.destination_flock_id,
        new_flock_code=payload.new_flock_code,
        new_flock_name=payload.new_flock_name,
        notes=payload.notes,
        event_id=payload.event_id,
        user=user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(batch)
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    return _enrich_batch(batch, flocks_map)


@router.post("/batches/{batch_id}/cancel", response_model=HatcheryBatchOut)
def cancel_batch(
    batch_id: int,
    request: Request,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    batch = db.get(HatcheryBatch, batch_id)
    if not batch:
        raise HTTPException(status_code=404, detail="Hatchery batch not found.")
    if batch.status != "incubating":
        raise HTTPException(status_code=400, detail="Only incubating batches can be cancelled.")
    batch.status = "cancelled"
    log_audit(db, "hatchery.cancel", "hatchery_batch", batch.id, user, {"batch_code": batch.batch_code}, get_client_ip(request))
    db.commit()
    db.refresh(batch)
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    return _enrich_batch(batch, flocks_map)
