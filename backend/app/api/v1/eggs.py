from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, get_current_user, get_db, require_roles
from app.models.core import User
from app.models.livestock import Flock, Shed
from app.models.production import EggCollection, EggInventoryLedger
from app.schemas.production import (
    EggCollectionCreate,
    EggCollectionOut,
    EggInventoryAdjustmentCreate,
    EggInventoryLedgerOut,
    EggInventorySummary,
)
from app.services.eggs import (
    enrich_collection_row,
    get_egg_inventory_summary,
    record_egg_collection,
    record_egg_inventory_event,
)

router = APIRouter(prefix="/eggs", tags=["Eggs & Inventory"])


@router.get("/collections", response_model=list[EggCollectionOut])
def list_collections(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    flock_id: Optional[int] = None,
    shed_id: Optional[int] = None,
    limit: int = Query(default=200, ge=1, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    sheds_map = {s.id: s.name for s in db.query(Shed).all()}
    q = db.query(EggCollection)
    if start_date:
        q = q.filter(EggCollection.collection_date >= start_date)
    if end_date:
        q = q.filter(EggCollection.collection_date <= end_date)
    if flock_id:
        q = q.filter(EggCollection.flock_id == flock_id)
    if shed_id:
        q = q.filter(EggCollection.shed_id == shed_id)
    rows = q.order_by(EggCollection.collection_date.desc(), EggCollection.id.desc()).limit(limit).all()
    return [
        EggCollectionOut(**enrich_collection_row(db, c, flocks_map.get(c.flock_id, ""), sheds_map.get(c.shed_id, "")))
        for c in rows
    ]


@router.post("/collections", response_model=EggCollectionOut, status_code=status.HTTP_201_CREATED)
def create_collection(
    payload: EggCollectionCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    col = record_egg_collection(
        db,
        collection_date=payload.collection_date,
        flock_id=payload.flock_id,
        shed_id=payload.shed_id,
        morning_qty=payload.morning_qty,
        afternoon_qty=payload.afternoon_qty,
        evening_qty=payload.evening_qty,
        good_qty=payload.good_qty,
        small_qty=payload.small_qty,
        cracked_qty=payload.cracked_qty,
        dirty_qty=payload.dirty_qty,
        rejected_qty=payload.rejected_qty,
        event_id=payload.event_id,
        notes=payload.notes,
        user=user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(col)
    flock = db.get(Flock, col.flock_id)
    shed = db.get(Shed, col.shed_id)
    return EggCollectionOut(**enrich_collection_row(db, col, flock.name if flock else "", shed.name if shed else ""))


@router.get("/inventory/summary", response_model=EggInventorySummary)
def inventory_summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return EggInventorySummary(**get_egg_inventory_summary(db))


@router.get("/inventory/ledger", response_model=list[EggInventoryLedgerOut])
def list_inventory_ledger(
    limit: int = Query(default=200, ge=1, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    rows = db.query(EggInventoryLedger).order_by(EggInventoryLedger.event_date.desc(), EggInventoryLedger.id.desc()).limit(limit).all()
    return [
        EggInventoryLedgerOut(
            id=r.id,
            event_id=r.event_id,
            event_date=r.event_date,
            event_type=r.event_type,
            quantity=r.quantity,
            quantity_delta=r.quantity_delta,
            flock_id=r.flock_id,
            flock_name=flocks_map.get(r.flock_id) if r.flock_id else None,
            reference_type=r.reference_type,
            reference_id=r.reference_id,
            notes=r.notes,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/inventory/adjust", response_model=EggInventoryLedgerOut, status_code=status.HTTP_201_CREATED)
def adjust_inventory(
    payload: EggInventoryAdjustmentCreate,
    request: Request,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    entry = record_egg_inventory_event(
        db,
        event_date=payload.event_date,
        event_type=payload.event_type,
        quantity=payload.quantity,
        flock_id=payload.flock_id,
        event_id=payload.event_id,
        notes=payload.notes,
        user=user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(entry)
    return EggInventoryLedgerOut(
        id=entry.id,
        event_id=entry.event_id,
        event_date=entry.event_date,
        event_type=entry.event_type,
        quantity=entry.quantity,
        quantity_delta=entry.quantity_delta,
        flock_id=entry.flock_id,
        flock_name=None,
        reference_type=entry.reference_type,
        reference_id=entry.reference_id,
        notes=entry.notes,
        created_at=entry.created_at,
    )
