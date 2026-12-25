from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, get_current_user, get_db, require_roles
from app.models.core import User
from app.models.livestock import Shed
from app.schemas.farm import ShedCreate, ShedOut, ShedUpdate
from app.services.audit import log_audit
from app.services.population import get_shed_occupancy

router = APIRouter(prefix="/sheds", tags=["Sheds"])


def _enrich_shed(db: Session, s: Shed) -> ShedOut:
    occ = get_shed_occupancy(db, s.id)
    return ShedOut(
        id=s.id,
        name=s.name,
        code=s.code,
        shed_type=s.shed_type,
        capacity=s.capacity,
        notes=s.notes,
        is_active=s.is_active,
        current_occupancy=occ,
        available_capacity=max(0, s.capacity - occ),
        utilization_pct=round((occ / s.capacity) * 100.0, 1) if s.capacity > 0 else 0.0,
        created_at=s.created_at,
    )


@router.get("", response_model=list[ShedOut])
def list_sheds(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sheds = db.query(Shed).order_by(Shed.name.asc()).all()
    return [_enrich_shed(db, s) for s in sheds]


@router.post("", response_model=ShedOut, status_code=status.HTTP_201_CREATED)
def create_shed(
    payload: ShedCreate,
    request: Request,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    if db.query(Shed).filter(or_(Shed.name == payload.name.strip(), Shed.code == payload.code.strip().upper())).first():
        raise HTTPException(status_code=409, detail="A shed with this name or code already exists.")
    shed = Shed(
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        shed_type=payload.shed_type,
        capacity=payload.capacity,
        notes=payload.notes,
        is_active=payload.is_active,
    )
    db.add(shed)
    db.flush()
    log_audit(
        db,
        action="shed.create",
        entity_type="shed",
        entity_id=shed.id,
        user=user,
        details={"name": shed.name, "code": shed.code, "capacity": shed.capacity},
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(shed)
    return _enrich_shed(db, shed)


@router.put("/{shed_id}", response_model=ShedOut)
def update_shed(
    shed_id: int,
    payload: ShedUpdate,
    request: Request,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    shed = db.get(Shed, shed_id)
    if not shed:
        raise HTTPException(status_code=404, detail="Shed not found.")
    data = payload.model_dump(exclude_unset=True)
    if "code" in data and data["code"]:
        data["code"] = data["code"].strip().upper()
    for k, v in data.items():
        setattr(shed, k, v)
    log_audit(
        db,
        action="shed.update",
        entity_type="shed",
        entity_id=shed.id,
        user=user,
        details=data,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(shed)
    return _enrich_shed(db, shed)
