from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, get_current_user, get_db, require_roles
from app.models.core import User
from app.models.inventory_care import FeedLedger, FeedProduct
from app.models.livestock import Flock
from app.schemas.inventory_care import (
    FeedLedgerCreate,
    FeedLedgerOut,
    FeedProductCreate,
    FeedProductOut,
    FeedProductUpdate,
)
from app.services.audit import log_audit
from app.services.feed import get_feed_on_hand, record_feed_event

router = APIRouter(prefix="/feed", tags=["Feed Management"])


def _enrich_product(db: Session, p: FeedProduct) -> FeedProductOut:
    bal = get_feed_on_hand(db, p.id)
    return FeedProductOut(
        id=p.id,
        name=p.name,
        category=p.category,
        unit=p.unit,
        reorder_threshold=p.reorder_threshold,
        unit_cost_default=p.unit_cost_default,
        supplier=p.supplier,
        notes=p.notes,
        is_active=p.is_active,
        on_hand=bal,
        is_low_stock=bal <= p.reorder_threshold,
        created_at=p.created_at,
    )


@router.get("/products", response_model=list[FeedProductOut])
def list_products(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    products = db.query(FeedProduct).order_by(FeedProduct.name.asc()).all()
    return [_enrich_product(db, p) for p in products]


@router.post("/products", response_model=FeedProductOut, status_code=status.HTTP_201_CREATED)
def create_product(
    payload: FeedProductCreate,
    request: Request,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    if db.query(FeedProduct).filter(FeedProduct.name == payload.name.strip()).first():
        raise HTTPException(status_code=409, detail="A feed product with this name already exists.")
    p = FeedProduct(**{**payload.model_dump(), "name": payload.name.strip()})
    db.add(p)
    db.flush()
    log_audit(db, "feed_product.create", "feed_product", p.id, user, {"name": p.name}, get_client_ip(request))
    db.commit()
    db.refresh(p)
    return _enrich_product(db, p)


@router.put("/products/{product_id}", response_model=FeedProductOut)
def update_product(
    product_id: int,
    payload: FeedProductUpdate,
    request: Request,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    p = db.get(FeedProduct, product_id)
    if not p:
        raise HTTPException(status_code=404, detail="Feed product not found.")
    data = payload.model_dump(exclude_unset=True)
    for k, v in data.items():
        setattr(p, k, v)
    log_audit(db, "feed_product.update", "feed_product", p.id, user, data, get_client_ip(request))
    db.commit()
    db.refresh(p)
    return _enrich_product(db, p)


@router.get("/ledger", response_model=list[FeedLedgerOut])
def list_ledger(
    feed_product_id: Optional[int] = None,
    limit: int = Query(default=200, ge=1, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    prods = {p.id: p for p in db.query(FeedProduct).all()}
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    q = db.query(FeedLedger)
    if feed_product_id:
        q = q.filter(FeedLedger.feed_product_id == feed_product_id)
    rows = q.order_by(FeedLedger.event_date.desc(), FeedLedger.id.desc()).limit(limit).all()
    return [
        FeedLedgerOut(
            id=r.id,
            event_id=r.event_id,
            event_date=r.event_date,
            feed_product_id=r.feed_product_id,
            feed_product_name=prods[r.feed_product_id].name if r.feed_product_id in prods else None,
            unit=prods[r.feed_product_id].unit if r.feed_product_id in prods else None,
            event_type=r.event_type,
            quantity=r.quantity,
            quantity_delta=r.quantity_delta,
            unit_cost=r.unit_cost,
            total_cost=r.total_cost,
            flock_id=r.flock_id,
            flock_name=flocks_map.get(r.flock_id) if r.flock_id else None,
            shed_id=r.shed_id,
            supplier=r.supplier,
            notes=r.notes,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/ledger", response_model=FeedLedgerOut, status_code=status.HTTP_201_CREATED)
def add_ledger_entry(
    payload: FeedLedgerCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.event_type in ("adjustment_in", "adjustment_out") and user.role not in ("admin", "manager"):
        raise HTTPException(status_code=403, detail="Only admin or manager can record feed stock adjustments.")
    entry = record_feed_event(
        db,
        feed_product_id=payload.feed_product_id,
        event_date=payload.event_date,
        event_type=payload.event_type,
        quantity=payload.quantity,
        unit_cost=payload.unit_cost,
        flock_id=payload.flock_id,
        shed_id=payload.shed_id,
        supplier=payload.supplier,
        record_expense=payload.record_expense,
        payment_method=payload.payment_method,
        event_id=payload.event_id,
        notes=payload.notes,
        user=user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(entry)
    p = db.get(FeedProduct, entry.feed_product_id)
    flock = db.get(Flock, entry.flock_id) if entry.flock_id else None
    return FeedLedgerOut(
        id=entry.id,
        event_id=entry.event_id,
        event_date=entry.event_date,
        feed_product_id=entry.feed_product_id,
        feed_product_name=p.name if p else None,
        unit=p.unit if p else None,
        event_type=entry.event_type,
        quantity=entry.quantity,
        quantity_delta=entry.quantity_delta,
        unit_cost=entry.unit_cost,
        total_cost=entry.total_cost,
        flock_id=entry.flock_id,
        flock_name=flock.name if flock else None,
        shed_id=entry.shed_id,
        supplier=entry.supplier,
        notes=entry.notes,
        created_at=entry.created_at,
    )
