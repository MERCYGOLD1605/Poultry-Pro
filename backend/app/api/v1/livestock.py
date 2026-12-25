from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, get_current_user, get_db, require_roles
from app.models.core import User
from app.models.livestock import (
    Bird,
    Breed,
    Flock,
    LayingStatusEvent,
    PopulationLedger,
    Shed,
)
from app.schemas.farm import BreedCreate, BreedOut
from app.schemas.livestock import (
    BirdCreate,
    BirdOut,
    FlockCreate,
    FlockOut,
    FlockUpdate,
    LayingStatusCreate,
    LayingStatusOut,
    PopulationEventCreate,
    PopulationLedgerOut,
    ShedTransferCreate,
)
from app.services.audit import ensure_unique_event, get_farm_settings, log_audit, resolve_event_id
from app.services.population import (
    classify_age_class,
    get_flock_balance,
    get_flock_shed_breakdown,
    get_latest_laying_status,
    record_population_event,
    record_shed_transfer,
)

router = APIRouter(tags=["Livestock & Population"])


# --- Breeds ---
@router.get("/breeds", response_model=list[BreedOut])
def list_breeds(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [BreedOut.model_validate(b) for b in db.query(Breed).order_by(Breed.name.asc()).all()]


@router.post("/breeds", response_model=BreedOut, status_code=status.HTTP_201_CREATED)
def create_breed(
    payload: BreedCreate,
    request: Request,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    if db.query(Breed).filter(Breed.name == payload.name.strip()).first():
        raise HTTPException(status_code=409, detail="Breed already exists.")
    b = Breed(name=payload.name.strip(), purpose=payload.purpose, description=payload.description)
    db.add(b)
    db.flush()
    log_audit(db, "breed.create", "breed", b.id, user, {"name": b.name}, get_client_ip(request))
    db.commit()
    db.refresh(b)
    return BreedOut.model_validate(b)


# --- Flocks ---
def _enrich_flock(db: Session, f: Flock, settings, breeds_map: dict, sheds_map: dict) -> FlockOut:
    live = get_flock_balance(db, f.id)
    eligible, laying, lstatus = get_latest_laying_status(db, f.id)
    breakdown = get_flock_shed_breakdown(db, f.id)
    return FlockOut(
        id=f.id,
        code=f.code,
        name=f.name,
        breed_id=f.breed_id,
        breed_name=breeds_map.get(f.breed_id),
        primary_shed_id=f.primary_shed_id,
        primary_shed_name=sheds_map.get(f.primary_shed_id),
        hatch_date=f.hatch_date,
        age_class_override=f.age_class_override,
        current_age_class=classify_age_class(f.hatch_date, f.age_class_override, settings),
        sex=f.sex,
        purpose=f.purpose,
        source=f.source,
        status=f.status,
        live_birds=live,
        eligible_hens=eligible,
        laying_hens=laying,
        laying_status=lstatus,
        shed_breakdown=breakdown,
        notes=f.notes,
        created_at=f.created_at,
    )


@router.get("/flocks", response_model=list[FlockOut])
def list_flocks(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_farm_settings(db)
    breeds_map = {b.id: b.name for b in db.query(Breed).all()}
    sheds_map = {s.id: s.name for s in db.query(Shed).all()}
    q = db.query(Flock).filter(Flock.is_individual_group == False)  # noqa: E712
    if status_filter:
        q = q.filter(Flock.status == status_filter)
    flocks = q.order_by(Flock.created_at.desc()).all()
    return [_enrich_flock(db, f, settings, breeds_map, sheds_map) for f in flocks]


@router.post("/flocks", response_model=FlockOut, status_code=status.HTTP_201_CREATED)
def create_flock(
    payload: FlockCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    code = payload.code.strip().upper()
    if db.query(Flock).filter(Flock.code == code).first():
        raise HTTPException(status_code=409, detail=f"Flock code '{code}' already exists.")
    if not db.get(Shed, payload.primary_shed_id):
        raise HTTPException(status_code=404, detail="Primary shed not found.")
    if payload.breed_id and not db.get(Breed, payload.breed_id):
        raise HTTPException(status_code=404, detail="Breed not found.")

    flock = Flock(
        code=code,
        name=payload.name.strip(),
        breed_id=payload.breed_id,
        primary_shed_id=payload.primary_shed_id,
        hatch_date=payload.hatch_date,
        age_class_override=payload.age_class_override,
        sex=payload.sex,
        purpose=payload.purpose,
        source=payload.source,
        status="active",
        notes=payload.notes,
    )
    db.add(flock)
    db.flush()

    if payload.initial_quantity > 0:
        record_population_event(
            db,
            event_date=payload.entry_date or date.today(),
            event_type=payload.source,
            flock_id=flock.id,
            shed_id=payload.primary_shed_id,
            quantity=payload.initial_quantity,
            event_id=payload.event_id,
            reference_type="flock_registration",
            reference_id=str(flock.id),
            notes=f"Initial {payload.source} balance for flock {flock.code}",
            user=user,
            ip_address=get_client_ip(request),
        )

    log_audit(
        db,
        "flock.create",
        "flock",
        flock.id,
        user,
        {"code": flock.code, "initial_quantity": payload.initial_quantity},
        get_client_ip(request),
    )
    db.commit()
    db.refresh(flock)

    settings = get_farm_settings(db)
    breeds_map = {b.id: b.name for b in db.query(Breed).all()}
    sheds_map = {s.id: s.name for s in db.query(Shed).all()}
    return _enrich_flock(db, flock, settings, breeds_map, sheds_map)


@router.put("/flocks/{flock_id}", response_model=FlockOut)
def update_flock(
    flock_id: int,
    payload: FlockUpdate,
    request: Request,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    flock = db.get(Flock, flock_id)
    if not flock:
        raise HTTPException(status_code=404, detail="Flock not found.")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(flock, k, v)
    log_audit(db, "flock.update", "flock", flock.id, user, data, get_client_ip(request))
    db.commit()
    db.refresh(flock)

    settings = get_farm_settings(db)
    breeds_map = {b.id: b.name for b in db.query(Breed).all()}
    sheds_map = {s.id: s.name for s in db.query(Shed).all()}
    return _enrich_flock(db, flock, settings, breeds_map, sheds_map)


# --- Individual Birds ---
@router.get("/birds", response_model=list[BirdOut])
def list_birds(
    flock_id: Optional[int] = None,
    shed_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    settings = get_farm_settings(db)
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    breeds_map = {b.id: b.name for b in db.query(Breed).all()}
    sheds_map = {s.id: s.name for s in db.query(Shed).all()}
    q = db.query(Bird)
    if flock_id:
        q = q.filter(Bird.flock_id == flock_id)
    if shed_id:
        q = q.filter(Bird.shed_id == shed_id)
    birds = q.order_by(Bird.created_at.desc()).all()
    return [
        BirdOut(
            id=b.id,
            tag_id=b.tag_id,
            name=b.name,
            flock_id=b.flock_id,
            flock_name=flocks_map.get(b.flock_id),
            breed_id=b.breed_id,
            breed_name=breeds_map.get(b.breed_id),
            shed_id=b.shed_id,
            shed_name=sheds_map.get(b.shed_id),
            hatch_date=b.hatch_date,
            current_age_class=classify_age_class(b.hatch_date, b.age_class_override, settings),
            sex=b.sex,
            status=b.status,
            notes=b.notes,
            created_at=b.created_at,
        )
        for b in birds
    ]


@router.post("/birds", response_model=BirdOut, status_code=status.HTTP_201_CREATED)
def create_bird(
    payload: BirdCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    tag = payload.tag_id.strip().upper()
    if db.query(Bird).filter(Bird.tag_id == tag).first():
        raise HTTPException(status_code=409, detail=f"Bird tag '{tag}' already exists.")
    if not db.get(Shed, payload.shed_id):
        raise HTTPException(status_code=404, detail="Shed not found.")

    flock_id = payload.flock_id
    if not flock_id:
        ind_code = f"IND-{payload.shed_id}"
        ind_flock = db.query(Flock).filter(Flock.code == ind_code).first()
        if not ind_flock:
            ind_flock = Flock(
                code=ind_code,
                name=f"Individual Birds (Shed {payload.shed_id})",
                primary_shed_id=payload.shed_id,
                is_individual_group=True,
                sex="mixed",
                status="active",
                source=payload.source,
            )
            db.add(ind_flock)
            db.flush()
        flock_id = ind_flock.id

    bird = Bird(
        tag_id=tag,
        name=payload.name.strip(),
        flock_id=flock_id,
        breed_id=payload.breed_id,
        shed_id=payload.shed_id,
        hatch_date=payload.hatch_date,
        age_class_override=payload.age_class_override,
        sex=payload.sex,
        status="alive",
        notes=payload.notes,
    )
    db.add(bird)
    db.flush()

    record_population_event(
        db,
        event_date=payload.entry_date or date.today(),
        event_type=payload.source,
        flock_id=flock_id,
        shed_id=payload.shed_id,
        bird_id=bird.id,
        quantity=1,
        event_id=payload.event_id,
        reference_type="bird_registration",
        reference_id=str(bird.id),
        notes=f"Registered individual bird {tag}",
        user=user,
        ip_address=get_client_ip(request),
    )

    log_audit(db, "bird.create", "bird", bird.id, user, {"tag_id": tag}, get_client_ip(request))
    db.commit()
    db.refresh(bird)

    settings = get_farm_settings(db)
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    breeds_map = {b.id: b.name for b in db.query(Breed).all()}
    sheds_map = {s.id: s.name for s in db.query(Shed).all()}
    return BirdOut(
        id=bird.id,
        tag_id=bird.tag_id,
        name=bird.name,
        flock_id=bird.flock_id,
        flock_name=flocks_map.get(bird.flock_id),
        breed_id=bird.breed_id,
        breed_name=breeds_map.get(bird.breed_id),
        shed_id=bird.shed_id,
        shed_name=sheds_map.get(bird.shed_id),
        hatch_date=bird.hatch_date,
        current_age_class=classify_age_class(bird.hatch_date, bird.age_class_override, settings),
        sex=bird.sex,
        status=bird.status,
        notes=bird.notes,
        created_at=bird.created_at,
    )


# --- Population Ledger & Shed Transfers ---
@router.get("/population-ledger", response_model=list[PopulationLedgerOut])
def list_population_ledger(
    flock_id: Optional[int] = None,
    shed_id: Optional[int] = None,
    event_type: Optional[str] = None,
    limit: int = Query(default=200, ge=1, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    sheds_map = {s.id: s.name for s in db.query(Shed).all()}
    birds_map = {b.id: b.tag_id for b in db.query(Bird).all()}

    q = db.query(PopulationLedger)
    if flock_id:
        q = q.filter(PopulationLedger.flock_id == flock_id)
    if shed_id:
        q = q.filter(PopulationLedger.shed_id == shed_id)
    if event_type:
        q = q.filter(PopulationLedger.event_type == event_type)
    rows = q.order_by(PopulationLedger.event_date.desc(), PopulationLedger.id.desc()).limit(limit).all()
    return [
        PopulationLedgerOut(
            id=r.id,
            event_id=r.event_id,
            event_date=r.event_date,
            event_type=r.event_type,
            flock_id=r.flock_id,
            flock_name=flocks_map.get(r.flock_id),
            bird_id=r.bird_id,
            bird_tag=birds_map.get(r.bird_id) if r.bird_id else None,
            shed_id=r.shed_id,
            shed_name=sheds_map.get(r.shed_id),
            quantity=r.quantity,
            quantity_delta=r.quantity_delta,
            reference_type=r.reference_type,
            reference_id=r.reference_id,
            transfer_pair_id=r.transfer_pair_id,
            notes=r.notes,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/population-ledger", response_model=PopulationLedgerOut, status_code=status.HTTP_201_CREATED)
def add_population_event(
    payload: PopulationEventCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.event_type in ("adjustment_in", "adjustment_out") and user.role not in ("admin", "manager"):
        raise HTTPException(status_code=403, detail="Only admin or manager can record population adjustments.")
    entry = record_population_event(
        db,
        event_date=payload.event_date,
        event_type=payload.event_type,
        flock_id=payload.flock_id,
        shed_id=payload.shed_id,
        bird_id=payload.bird_id,
        quantity=payload.quantity,
        event_id=payload.event_id,
        notes=payload.notes,
        user=user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(entry)
    flock = db.get(Flock, entry.flock_id)
    shed = db.get(Shed, entry.shed_id)
    return PopulationLedgerOut(
        id=entry.id,
        event_id=entry.event_id,
        event_date=entry.event_date,
        event_type=entry.event_type,
        flock_id=entry.flock_id,
        flock_name=flock.name if flock else None,
        bird_id=entry.bird_id,
        bird_tag=None,
        shed_id=entry.shed_id,
        shed_name=shed.name if shed else None,
        quantity=entry.quantity,
        quantity_delta=entry.quantity_delta,
        reference_type=entry.reference_type,
        reference_id=entry.reference_id,
        transfer_pair_id=entry.transfer_pair_id,
        notes=entry.notes,
        created_at=entry.created_at,
    )


@router.post("/population-ledger/transfer", status_code=status.HTTP_201_CREATED)
def transfer_between_sheds(
    payload: ShedTransferCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    out_e, in_e = record_shed_transfer(
        db,
        event_date=payload.event_date,
        flock_id=payload.flock_id,
        from_shed_id=payload.from_shed_id,
        to_shed_id=payload.to_shed_id,
        quantity=payload.quantity,
        event_id=payload.event_id,
        bird_id=payload.bird_id,
        notes=payload.notes,
        user=user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    return {
        "message": f"Transferred {payload.quantity} bird(s) successfully. Farm-wide total unchanged.",
        "transfer_pair_id": out_e.transfer_pair_id,
        "out_ledger_id": out_e.id,
        "in_ledger_id": in_e.id,
    }


# --- Laying Status Events (FR-05) ---
@router.get("/laying-status", response_model=list[LayingStatusOut])
def list_laying_status(
    flock_id: Optional[int] = None,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    q = db.query(LayingStatusEvent)
    if flock_id:
        q = q.filter(LayingStatusEvent.flock_id == flock_id)
    rows = q.order_by(LayingStatusEvent.effective_date.desc(), LayingStatusEvent.id.desc()).all()
    return [
        LayingStatusOut(
            id=r.id,
            event_id=r.event_id,
            flock_id=r.flock_id,
            flock_name=flocks_map.get(r.flock_id),
            bird_id=r.bird_id,
            effective_date=r.effective_date,
            eligible_hens=r.eligible_hens,
            laying_hens=r.laying_hens,
            status=r.status,
            notes=r.notes,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/laying-status", response_model=LayingStatusOut, status_code=status.HTTP_201_CREATED)
def create_laying_status(
    payload: LayingStatusCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    ev_id = resolve_event_id(payload.event_id)
    ensure_unique_event(db, LayingStatusEvent, ev_id, "laying status event")
    flock = db.get(Flock, payload.flock_id)
    if not flock:
        raise HTTPException(status_code=404, detail="Flock not found.")
    live = get_flock_balance(db, payload.flock_id)
    if payload.eligible_hens > live:
        raise HTTPException(
            status_code=400,
            detail=f"Eligible hens ({payload.eligible_hens}) cannot exceed live birds in flock ({live}).",
        )

    ev = LayingStatusEvent(
        event_id=ev_id,
        flock_id=payload.flock_id,
        bird_id=payload.bird_id,
        effective_date=payload.effective_date,
        eligible_hens=payload.eligible_hens,
        laying_hens=payload.laying_hens,
        status=payload.status,
        notes=payload.notes,
        created_by=user.id,
    )
    db.add(ev)
    db.flush()
    log_audit(
        db,
        "laying_status.create",
        "laying_status_event",
        ev.id,
        user,
        {"flock_id": flock.id, "eligible_hens": ev.eligible_hens, "laying_hens": ev.laying_hens, "status": ev.status},
        get_client_ip(request),
    )
    db.commit()
    db.refresh(ev)
    return LayingStatusOut(
        id=ev.id,
        event_id=ev.event_id,
        flock_id=ev.flock_id,
        flock_name=flock.name,
        bird_id=ev.bird_id,
        effective_date=ev.effective_date,
        eligible_hens=ev.eligible_hens,
        laying_hens=ev.laying_hens,
        status=ev.status,
        notes=ev.notes,
        created_at=ev.created_at,
    )
