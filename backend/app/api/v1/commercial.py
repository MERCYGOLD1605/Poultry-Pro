from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, get_current_user, get_db, require_roles
from app.models.commercial import Customer, Expense, Payment, Sale
from app.models.core import User
from app.models.livestock import Flock, Shed
from app.schemas.commercial import (
    CustomerCreate,
    CustomerOut,
    ExpenseCreate,
    ExpenseOut,
    FinanceSummary,
    PaymentCreate,
    PaymentOut,
    SaleCreate,
    SaleOut,
)
from app.services.audit import ensure_unique_event, log_audit, resolve_event_id
from app.services.commercial import (
    get_finance_summary,
    get_sale_paid_amount,
    record_payment,
    record_sale,
)

router = APIRouter(tags=["Sales & Finance"])


# --- Customers ---
@router.get("/customers", response_model=list[CustomerOut])
def list_customers(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [CustomerOut.model_validate(c) for c in db.query(Customer).order_by(Customer.name.asc()).all()]


@router.post("/customers", response_model=CustomerOut, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = Customer(**{**payload.model_dump(), "name": payload.name.strip()})
    db.add(c)
    db.flush()
    log_audit(db, "customer.create", "customer", c.id, user, {"name": c.name}, get_client_ip(request))
    db.commit()
    db.refresh(c)
    return CustomerOut.model_validate(c)


# --- Sales ---
def _enrich_sale(db: Session, s: Sale, flocks_map: dict, sheds_map: dict) -> SaleOut:
    paid = get_sale_paid_amount(db, s.id)
    return SaleOut(
        id=s.id,
        event_id=s.event_id,
        sale_number=s.sale_number,
        sale_date=s.sale_date,
        customer_id=s.customer_id,
        customer_name_snapshot=s.customer_name_snapshot,
        sale_type=s.sale_type,
        flock_id=s.flock_id,
        flock_name=flocks_map.get(s.flock_id) if s.flock_id else None,
        bird_id=s.bird_id,
        shed_id=s.shed_id,
        shed_name=sheds_map.get(s.shed_id) if s.shed_id else None,
        quantity=s.quantity,
        unit_price=s.unit_price,
        total_amount=s.total_amount,
        discount=s.discount,
        net_amount=s.net_amount,
        amount_paid=paid,
        balance_due=round(max(0.0, s.net_amount - paid), 2),
        payment_status=s.payment_status,
        notes=s.notes,
        created_at=s.created_at,
    )


@router.get("/sales", response_model=list[SaleOut])
def list_sales(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    sale_type: Optional[str] = None,
    payment_status: Optional[str] = None,
    limit: int = Query(default=200, ge=1, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    sheds_map = {s.id: s.name for s in db.query(Shed).all()}
    q = db.query(Sale)
    if start_date:
        q = q.filter(Sale.sale_date >= start_date)
    if end_date:
        q = q.filter(Sale.sale_date <= end_date)
    if sale_type:
        q = q.filter(Sale.sale_type == sale_type)
    if payment_status:
        q = q.filter(Sale.payment_status == payment_status)
    rows = q.order_by(Sale.sale_date.desc(), Sale.id.desc()).limit(limit).all()
    return [_enrich_sale(db, s, flocks_map, sheds_map) for s in rows]


@router.post("/sales", response_model=SaleOut, status_code=status.HTTP_201_CREATED)
def create_sale(
    payload: SaleCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sale = record_sale(
        db,
        sale_date=payload.sale_date,
        sale_type=payload.sale_type,
        quantity=payload.quantity,
        unit_price=payload.unit_price,
        discount=payload.discount,
        customer_id=payload.customer_id,
        customer_name=payload.customer_name,
        flock_id=payload.flock_id,
        bird_id=payload.bird_id,
        shed_id=payload.shed_id,
        initial_payment_amount=payload.initial_payment_amount,
        payment_method=payload.payment_method,
        payment_reference=payload.payment_reference,
        notes=payload.notes,
        event_id=payload.event_id,
        user=user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(sale)
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    sheds_map = {s.id: s.name for s in db.query(Shed).all()}
    return _enrich_sale(db, sale, flocks_map, sheds_map)


# --- Payments ---
@router.get("/payments", response_model=list[PaymentOut])
def list_payments(
    sale_id: Optional[int] = None,
    limit: int = Query(default=200, ge=1, le=1000),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    sales_map = {s.id: s.sale_number for s in db.query(Sale).all()}
    q = db.query(Payment)
    if sale_id:
        q = q.filter(Payment.sale_id == sale_id)
    rows = q.order_by(Payment.payment_date.desc(), Payment.id.desc()).limit(limit).all()
    return [
        PaymentOut(
            id=p.id,
            event_id=p.event_id,
            sale_id=p.sale_id,
            sale_number=sales_map.get(p.sale_id),
            payment_date=p.payment_date,
            amount=p.amount,
            method=p.method,
            reference=p.reference,
            notes=p.notes,
            created_at=p.created_at,
        )
        for p in rows
    ]


@router.post("/payments", response_model=PaymentOut, status_code=status.HTTP_201_CREATED)
def add_payment(
    payload: PaymentCreate,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    pay = record_payment(
        db,
        sale_id=payload.sale_id,
        payment_date=payload.payment_date,
        amount=payload.amount,
        method=payload.method,
        reference=payload.reference,
        notes=payload.notes,
        event_id=payload.event_id,
        user=user,
        ip_address=get_client_ip(request),
    )
    db.commit()
    db.refresh(pay)
    sale = db.get(Sale, pay.sale_id)
    return PaymentOut(
        id=pay.id,
        event_id=pay.event_id,
        sale_id=pay.sale_id,
        sale_number=sale.sale_number if sale else None,
        payment_date=pay.payment_date,
        amount=pay.amount,
        method=pay.method,
        reference=pay.reference,
        notes=pay.notes,
        created_at=pay.created_at,
    )


# --- Expenses & Finance Summary ---
@router.get("/expenses", response_model=list[ExpenseOut])
def list_expenses(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    category: Optional[str] = None,
    limit: int = Query(default=200, ge=1, le=1000),
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    q = db.query(Expense)
    if start_date:
        q = q.filter(Expense.expense_date >= start_date)
    if end_date:
        q = q.filter(Expense.expense_date <= end_date)
    if category:
        q = q.filter(Expense.category == category)
    rows = q.order_by(Expense.expense_date.desc(), Expense.id.desc()).limit(limit).all()
    return [ExpenseOut.model_validate(e) for e in rows]


@router.post("/expenses", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
def create_expense(
    payload: ExpenseCreate,
    request: Request,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    ev_id = resolve_event_id(payload.event_id)
    ensure_unique_event(db, Expense, ev_id, "expense")
    exp = Expense(
        event_id=ev_id,
        expense_date=payload.expense_date,
        category=payload.category.strip().lower(),
        description=payload.description.strip(),
        amount=round(payload.amount, 2),
        payment_method=payload.payment_method,
        vendor=payload.vendor.strip(),
        notes=payload.notes,
        created_by=user.id,
    )
    db.add(exp)
    db.flush()
    log_audit(db, "expense.create", "expense", exp.id, user, {"category": exp.category, "amount": exp.amount}, get_client_ip(request))
    db.commit()
    db.refresh(exp)
    return ExpenseOut.model_validate(exp)


@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(
    expense_id: int,
    request: Request,
    user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
):
    exp = db.get(Expense, expense_id)
    if not exp:
        raise HTTPException(status_code=404, detail="Expense not found.")
    if exp.source_type is not None:
        raise HTTPException(
            status_code=400,
            detail="Linked operational expenses cannot be deleted directly.",
        )
    log_audit(db, "expense.delete", "expense", exp.id, user, {"amount": exp.amount, "description": exp.description}, get_client_ip(request))
    db.delete(exp)
    db.commit()


@router.get("/finance/summary", response_model=FinanceSummary)
def finance_summary(
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    return FinanceSummary(**get_finance_summary(db, start_date, end_date))
