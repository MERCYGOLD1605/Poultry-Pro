from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, get_current_user, get_db
from app.models.core import User
from app.models.livestock import Bird, Flock
from app.models.production import WeightRecord
from app.schemas.production import WeightRecordCreate, WeightRecordOut
from app.services.audit import ensure_unique_event, log_audit, resolve_event_id
from app.services.dashboard import compute_weight_metrics

router = APIRouter(prefix="/weights", tags=["Weight Tracking"])


@router.get("/summary")
def weight_summary(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return compute_weight_metrics(db)


@router.get("", response_model=list[WeightRecordOut])
def list_weights(
    record_type: Optional[str] = None,
    flock_id: Optional[int] = None,
    bird_id: Optional[int] = None,
    limit: int = Query(default=200, ge=1, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    birds_map = {b.id: b.tag_id for b in db.query(Bird).all()}
    q = db.query(WeightRecord)
    if record_type:
        q = q.filter(WeightRecord.record_type == record_type)
    if flock_id:
        q = q.filter(WeightRecord.flock_id == flock_id)
    if bird_id:
        q = q.filter(WeightRecord.bird_id == bird_id)
    rows = q.order_by(WeightRecord.recorded_date.desc(), WeightRecord.id.desc()).limit(limit).all()
    return [
        WeightRecordOut(
            id=r.id,
            event_id=r.event_id,
            recorded_date=r.recorded_date,
            record_type=r.record_type,
            flock_id=r.flock_id,
            flock_name=flocks_map.get(r.flock_id) if r.flock_id else None,
            bird_id=r.bird_id,
            bird_tag=birds_map.get(r.bird_id) if r.bird_id else None,
            shed_id=r.shed_id,
            weight_value=r.weight_value,
            unit=r.unit,
            weight_grams=r.weight_grams,
            sample_size=r.sample_size,
            notes=r.notes,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("", response_model=WeightRecordOut, status_code=status.HTTP_201_CREATED)
def create_weight(
    payload: WeightRecordCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ev_id = resolve_event_id(payload.event_id)
    ensure_unique_event(db, WeightRecord, ev_id, "weight record")

    flock_id = payload.flock_id
    shed_id = payload.shed_id
    if payload.record_type == "individual":
        bird = db.get(Bird, payload.bird_id)
        if not bird:
            raise HTTPException(status_code=404, detail="Bird not found.")
        flock_id = flock_id or bird.flock_id
        shed_id = shed_id or bird.shed_id
    else:
        flock = db.get(Flock, payload.flock_id)
        if not flock:
            raise HTTPException(status_code=404, detail="Flock not found.")
        shed_id = shed_id or flock.primary_shed_id

    weight_grams = round(payload.weight_value * (1000.0 if payload.unit == "kg" else 1.0), 2)
    rec = WeightRecord(
        event_id=ev_id,
        recorded_date=payload.recorded_date,
        record_type=payload.record_type,
        flock_id=flock_id,
        bird_id=payload.bird_id,
        shed_id=shed_id,
        weight_value=payload.weight_value,
        unit=payload.unit,
        weight_grams=weight_grams,
        sample_size=payload.sample_size,
        notes=payload.notes,
        created_by=user.id,
    )
    db.add(rec)
    db.flush()
    log_audit(
        db,
        "weight.create",
        "weight_record",
        rec.id,
        user,
        {"record_type": rec.record_type, "weight_grams": weight_grams, "sample_size": rec.sample_size},
        get_client_ip(request),
    )
    db.commit()
    db.refresh(rec)

    flock = db.get(Flock, rec.flock_id) if rec.flock_id else None
    bird = db.get(Bird, rec.bird_id) if rec.bird_id else None
    return WeightRecordOut(
        id=rec.id,
        event_id=rec.event_id,
        recorded_date=rec.recorded_date,
        record_type=rec.record_type,
        flock_id=rec.flock_id,
        flock_name=flock.name if flock else None,
        bird_id=rec.bird_id,
        bird_tag=bird.tag_id if bird else None,
        shed_id=rec.shed_id,
        weight_value=rec.weight_value,
        unit=rec.unit,
        weight_grams=rec.weight_grams,
        sample_size=rec.sample_size,
        notes=rec.notes,
        created_at=rec.created_at,
    )
