from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, get_current_user, get_db
from app.models.commercial import Expense
from app.models.core import User
from app.models.inventory_care import HealthEvent, MortalityEvent, VaccinationSchedule
from app.models.livestock import Bird, Flock, Shed
from app.schemas.inventory_care import (
    HealthEventCreate,
    HealthEventOut,
    HealthEventUpdate,
    MortalityCreate,
    MortalityOut,
    VaccinationCreate,
    VaccinationOut,
    VaccinationUpdate,
)
from app.services.audit import ensure_unique_event, log_audit, resolve_event_id
from app.services.care import record_mortality

router = APIRouter(tags=["Health, Vaccination & Mortality"])


# --- Health Events ---
@router.get("/health-events", response_model=list[HealthEventOut])
def list_health_events(
    flock_id: Optional[int] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    q = db.query(HealthEvent)
    if flock_id:
        q = q.filter(HealthEvent.flock_id == flock_id)
    if status_filter:
        q = q.filter(HealthEvent.status == status_filter)
    rows = q.order_by(HealthEvent.event_date.desc(), HealthEvent.id.desc()).all()
    return [
        HealthEventOut(
            id=r.id,
            event_id=r.event_id,
            event_date=r.event_date,
            event_type=r.event_type,
            flock_id=r.flock_id,
            flock_name=flocks_map.get(r.flock_id),
            bird_id=r.bird_id,
            shed_id=r.shed_id,
            symptoms=r.symptoms,
            affected_count=r.affected_count,
            treatment=r.treatment,
            medication=r.medication,
            follow_up_date=r.follow_up_date,
            status=r.status,
            cost=r.cost,
            notes=r.notes,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/health-events", response_model=HealthEventOut, status_code=status.HTTP_201_CREATED)
def create_health_event(
    payload: HealthEventCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ev_id = resolve_event_id(payload.event_id)
    ensure_unique_event(db, HealthEvent, ev_id, "health event")
    flock = db.get(Flock, payload.flock_id)
    if not flock:
        raise HTTPException(status_code=404, detail="Flock not found.")

    ev = HealthEvent(
        event_id=ev_id,
        event_date=payload.event_date,
        event_type=payload.event_type,
        flock_id=payload.flock_id,
        bird_id=payload.bird_id,
        shed_id=payload.shed_id or flock.primary_shed_id,
        symptoms=payload.symptoms,
        affected_count=payload.affected_count,
        treatment=payload.treatment,
        medication=payload.medication,
        follow_up_date=payload.follow_up_date,
        status=payload.status,
        cost=payload.cost,
        notes=payload.notes,
        created_by=user.id,
    )
    db.add(ev)
    db.flush()

    if payload.record_expense and payload.cost > 0:
        db.add(
            Expense(
                event_id=f"{ev_id}:expense",
                expense_date=payload.event_date,
                category="health",
                description=f"Health/treatment for {flock.name}: {payload.medication or payload.event_type}",
                amount=round(payload.cost, 2),
                source_type="health_event",
                source_id=str(ev.id),
                notes=payload.notes,
                created_by=user.id,
            )
        )

    log_audit(db, "health.create", "health_event", ev.id, user, {"event_type": ev.event_type, "flock_id": flock.id}, get_client_ip(request))
    db.commit()
    db.refresh(ev)
    return HealthEventOut(
        id=ev.id,
        event_id=ev.event_id,
        event_date=ev.event_date,
        event_type=ev.event_type,
        flock_id=ev.flock_id,
        flock_name=flock.name,
        bird_id=ev.bird_id,
        shed_id=ev.shed_id,
        symptoms=ev.symptoms,
        affected_count=ev.affected_count,
        treatment=ev.treatment,
        medication=ev.medication,
        follow_up_date=ev.follow_up_date,
        status=ev.status,
        cost=ev.cost,
        notes=ev.notes,
        created_at=ev.created_at,
    )


@router.put("/health-events/{event_db_id}", response_model=HealthEventOut)
def update_health_event(
    event_db_id: int,
    payload: HealthEventUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ev = db.get(HealthEvent, event_db_id)
    if not ev:
        raise HTTPException(status_code=404, detail="Health event not found.")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(ev, k, v)
    log_audit(db, "health.update", "health_event", ev.id, user, data, get_client_ip(request))
    db.commit()
    db.refresh(ev)
    flock = db.get(Flock, ev.flock_id)
    return HealthEventOut(
        id=ev.id,
        event_id=ev.event_id,
        event_date=ev.event_date,
        event_type=ev.event_type,
        flock_id=ev.flock_id,
        flock_name=flock.name if flock else None,
        bird_id=ev.bird_id,
        shed_id=ev.shed_id,
        symptoms=ev.symptoms,
        affected_count=ev.affected_count,
        treatment=ev.treatment,
        medication=ev.medication,
        follow_up_date=ev.follow_up_date,
        status=ev.status,
        cost=ev.cost,
        notes=ev.notes,
        created_at=ev.created_at,
    )


# --- Vaccinations ---
@router.get("/vaccinations", response_model=list[VaccinationOut])
def list_vaccinations(
    flock_id: Optional[int] = None,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    q = db.query(VaccinationSchedule)
    if flock_id:
        q = q.filter(VaccinationSchedule.flock_id == flock_id)
    if status_filter:
        q = q.filter(VaccinationSchedule.status == status_filter)
    rows = q.order_by(VaccinationSchedule.scheduled_date.asc(), VaccinationSchedule.id.desc()).all()
    return [
        VaccinationOut(
            id=r.id,
            event_id=r.event_id,
            flock_id=r.flock_id,
            flock_name=flocks_map.get(r.flock_id),
            vaccine_name=r.vaccine_name,
            scheduled_date=r.scheduled_date,
            administered_date=r.administered_date,
            dose=r.dose,
            route=r.route,
            status=r.status,
            administered_by=r.administered_by,
            follow_up_date=r.follow_up_date,
            notes=r.notes,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/vaccinations", response_model=VaccinationOut, status_code=status.HTTP_201_CREATED)
def create_vaccination(
    payload: VaccinationCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ev_id = resolve_event_id(payload.event_id)
    ensure_unique_event(db, VaccinationSchedule, ev_id, "vaccination")
    flock = db.get(Flock, payload.flock_id)
    if not flock:
        raise HTTPException(status_code=404, detail="Flock not found.")
    v = VaccinationSchedule(
        event_id=ev_id,
        flock_id=payload.flock_id,
        vaccine_name=payload.vaccine_name.strip(),
        scheduled_date=payload.scheduled_date,
        administered_date=payload.administered_date,
        dose=payload.dose,
        route=payload.route,
        status=payload.status,
        administered_by=payload.administered_by,
        follow_up_date=payload.follow_up_date,
        notes=payload.notes,
        created_by=user.id,
    )
    db.add(v)
    db.flush()
    log_audit(db, "vaccination.create", "vaccination_schedule", v.id, user, {"vaccine": v.vaccine_name, "flock_id": flock.id}, get_client_ip(request))
    db.commit()
    db.refresh(v)
    return VaccinationOut(
        id=v.id,
        event_id=v.event_id,
        flock_id=v.flock_id,
        flock_name=flock.name,
        vaccine_name=v.vaccine_name,
        scheduled_date=v.scheduled_date,
        administered_date=v.administered_date,
        dose=v.dose,
        route=v.route,
        status=v.status,
        administered_by=v.administered_by,
        follow_up_date=v.follow_up_date,
        notes=v.notes,
        created_at=v.created_at,
    )


@router.put("/vaccinations/{vax_id}", response_model=VaccinationOut)
def update_vaccination(
    vax_id: int,
    payload: VaccinationUpdate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    v = db.get(VaccinationSchedule, vax_id)
    if not v:
        raise HTTPException(status_code=404, detail="Vaccination record not found.")
    data = payload.model_dump(exclude_unset=True)
    for k, val in data.items():
        setattr(v, k, val)
    log_audit(db, "vaccination.update", "vaccination_schedule", v.id, user, data, get_client_ip(request))
    db.commit()
    db.refresh(v)
    flock = db.get(Flock, v.flock_id)
    return VaccinationOut(
        id=v.id,
        event_id=v.event_id,
        flock_id=v.flock_id,
        flock_name=flock.name if flock else None,
        vaccine_name=v.vaccine_name,
        scheduled_date=v.scheduled_date,
        administered_date=v.administered_date,
        dose=v.dose,
        route=v.route,
        status=v.status,
        administered_by=v.administered_by,
        follow_up_date=v.follow_up_date,
        notes=v.notes,
        created_at=v.created_at,
    )


# --- Mortality (atomic with PopulationLedger!) ---
@router.get("/mortality", response_model=list[MortalityOut])
def list_mortality(
    flock_id: Optional[int] = None,
    limit: int = Query(default=200, ge=1, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    sheds_map = {s.id: s.name for s in db.query(Shed).all()}
    birds_map = {b.id: b.tag_id for b in db.query(Bird).all()}
    q = db.query(MortalityEvent)
    if flock_id:
        q = q.filter(MortalityEvent.flock_id == flock_id)
    rows = q.order_by(MortalityEvent.event_date.desc(), MortalityEvent.id.desc()).limit(limit).all()
    return [
        MortalityOut(
            id=r.id,
            event_id=r.event_id,
            event_date=r.event_date,
            flock_id=r.flock_id,
            flock_name=flocks_map.get(r.flock_id),
            bird_id=r.bird_id,
            bird_tag=birds_map.get(r.bird_id) if r.bird_id else None,
            shed_id=r.shed_id,
            shed_name=sheds_map.get(r.shed_id),
            quantity=r.quantity,
            cause=r.cause,
            cause_details=r.cause_details,
            ledger_id=r.ledger_id,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/mortality", response_model=MortalityOut, status_code=status.HTTP_201_CREATED)
def add_mortality(
    payload: MortalityCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    mort = record_mortality(
        db,
        event_date=payload.event_date,
        flock_id=payload.flock_id,
        bird_id=payload.bird_id,
        shed_id=payload.shed_id,
        quantity=payload.quantity,
        cause=payload.cause,
        cause_details=payload.cause_details,
        event_id=payload.event_id,
        user=user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(mort)
    flock = db.get(Flock, mort.flock_id)
    shed = db.get(Shed, mort.shed_id)
    bird = db.get(Bird, mort.bird_id) if mort.bird_id else None
    return MortalityOut(
        id=mort.id,
        event_id=mort.event_id,
        event_date=mort.event_date,
        flock_id=mort.flock_id,
        flock_name=flock.name if flock else None,
        bird_id=mort.bird_id,
        bird_tag=bird.tag_id if bird else None,
        shed_id=mort.shed_id,
        shed_name=shed.name if shed else None,
        quantity=mort.quantity,
        cause=mort.cause,
        cause_details=mort.cause_details,
        ledger_id=mort.ledger_id,
        created_at=mort.created_at,
    )
