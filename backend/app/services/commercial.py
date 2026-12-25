from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.commercial import Customer, Expense, Payment, Sale
from app.models.core import User
from app.services.audit import ensure_unique_event, get_farm_settings, log_audit, resolve_event_id
from app.services.eggs import record_egg_inventory_event
from app.services.population import record_population_event


def _generate_sale_number(db: Session, sale_date: date) -> str:
    prefix = f"SAL-{sale_date.strftime('%Y%m%d')}"
    count = (
        db.query(func.count(Sale.id))
        .filter(Sale.sale_number.like(f"{prefix}-%"))
        .scalar()
        or 0
    )
    return f"{prefix}-{int(count) + 1:04d}"


def get_sale_paid_amount(db: Session, sale_id: int) -> float:
    return round(
        float(
            db.query(func.coalesce(func.sum(Payment.amount), 0.0))
            .filter(Payment.sale_id == sale_id)
            .scalar()
            or 0.0
        ),
        2,
    )


def update_sale_payment_status(db: Session, sale: Sale) -> float:
    paid = get_sale_paid_amount(db, sale.id)
    if paid <= 1e-6:
        sale.payment_status = "unpaid"
    elif paid + 1e-6 >= sale.net_amount:
        sale.payment_status = "paid"
    else:
        sale.payment_status = "partial"
    return paid


def record_sale(
    db: Session,
    *,
    sale_date: date,
    sale_type: str,
    quantity: int,
    unit_price: float,
    discount: float = 0.0,
    customer_id: Optional[int] = None,
    customer_name: Optional[str] = None,
    flock_id: Optional[int] = None,
    bird_id: Optional[int] = None,
    shed_id: Optional[int] = None,
    initial_payment_amount: float = 0.0,
    payment_method: str = "cash",
    payment_reference: str = "",
    notes: str = "",
    event_id: Optional[str] = None,
    user: Optional[User] = None,
    ip_address: Optional[str] = None,
) -> Sale:
    ev_id = resolve_event_id(event_id)
    ensure_unique_event(db, Sale, ev_id, "sale")

    total = round(quantity * unit_price, 2)
    if discount > total:
        raise HTTPException(status_code=400, detail="Discount cannot exceed total amount.")
    net = round(total - discount, 2)
    if initial_payment_amount > net + 1e-6:
        raise HTTPException(status_code=400, detail="Initial payment cannot exceed net sale amount.")

    cust_name = customer_name or "Walk-in Customer"
    if customer_id is not None:
        cust = db.get(Customer, customer_id)
        if not cust:
            raise HTTPException(status_code=404, detail=f"Customer {customer_id} not found.")
        cust_name = cust.name

    # Reconcile stock atomically BEFORE finalizing sale
    if sale_type == "eggs":
        record_egg_inventory_event(
            db,
            event_date=sale_date,
            event_type="sale",
            quantity=quantity,
            event_id=f"{ev_id}:eggs",
            flock_id=flock_id,
            reference_type="sale",
            reference_id=ev_id,
            notes=f"Egg sale to {cust_name}",
            user=user,
            ip_address=ip_address,
        )
    elif sale_type == "birds":
        if not flock_id or not shed_id:
            raise HTTPException(status_code=400, detail="flock_id and shed_id are required for bird sales.")
        record_population_event(
            db,
            event_date=sale_date,
            event_type="sale",
            flock_id=flock_id,
            shed_id=shed_id,
            quantity=quantity,
            bird_id=bird_id,
            event_id=f"{ev_id}:pop",
            reference_type="sale",
            reference_id=ev_id,
            notes=f"Bird sale to {cust_name}",
            user=user,
            ip_address=ip_address,
        )

    sale_number = _generate_sale_number(db, sale_date)
    sale = Sale(
        event_id=ev_id,
        sale_number=sale_number,
        sale_date=sale_date,
        customer_id=customer_id,
        customer_name_snapshot=cust_name,
        sale_type=sale_type,
        flock_id=flock_id,
        bird_id=bird_id,
        shed_id=shed_id,
        quantity=quantity,
        unit_price=round(unit_price, 4),
        total_amount=total,
        discount=round(discount, 2),
        net_amount=net,
        payment_status="paid" if net == 0 else "unpaid",
        notes=notes,
        created_by=user.id if user else None,
    )
    db.add(sale)
    db.flush()

    if initial_payment_amount > 0:
        payment = Payment(
            event_id=f"{ev_id}:pay",
            sale_id=sale.id,
            payment_date=sale_date,
            amount=round(initial_payment_amount, 2),
            method=payment_method,
            reference=payment_reference,
            notes=f"Initial payment for {sale_number}",
            created_by=user.id if user else None,
        )
        db.add(payment)
        db.flush()
        update_sale_payment_status(db, sale)

    log_audit(
        db,
        action="sale.create",
        entity_type="sale",
        entity_id=sale.id,
        user=user,
        details={
            "sale_number": sale_number,
            "sale_type": sale_type,
            "quantity": quantity,
            "net_amount": net,
            "initial_payment": initial_payment_amount,
        },
        ip_address=ip_address,
    )
    return sale


def record_payment(
    db: Session,
    *,
    sale_id: int,
    payment_date: date,
    amount: float,
    method: str = "cash",
    reference: str = "",
    notes: str = "",
    event_id: Optional[str] = None,
    user: Optional[User] = None,
    ip_address: Optional[str] = None,
) -> Payment:
    ev_id = resolve_event_id(event_id)
    ensure_unique_event(db, Payment, ev_id, "payment")

    sale = db.get(Sale, sale_id)
    if not sale:
        raise HTTPException(status_code=404, detail=f"Sale {sale_id} not found.")

    already_paid = get_sale_paid_amount(db, sale_id)
    remaining = round(sale.net_amount - already_paid, 2)
    if amount > remaining + 1e-6:
        raise HTTPException(
            status_code=400,
            detail=f"Payment amount ({amount:.2f}) exceeds remaining balance ({remaining:.2f}) for {sale.sale_number}.",
        )

    payment = Payment(
        event_id=ev_id,
        sale_id=sale_id,
        payment_date=payment_date,
        amount=round(amount, 2),
        method=method,
        reference=reference,
        notes=notes,
        created_by=user.id if user else None,
    )
    db.add(payment)
    db.flush()

    update_sale_payment_status(db, sale)
    log_audit(
        db,
        action="payment.create",
        entity_type="payment",
        entity_id=payment.id,
        user=user,
        details={"sale_number": sale.sale_number, "amount": amount, "method": method},
        ip_address=ip_address,
    )
    return payment


def get_finance_summary(
    db: Session, start_date: Optional[date] = None, end_date: Optional[date] = None
) -> dict:
    settings = get_farm_settings(db)

    sale_q = db.query(func.coalesce(func.sum(Sale.net_amount), 0.0))
    exp_q = db.query(func.coalesce(func.sum(Expense.amount), 0.0))
    pay_q = db.query(func.coalesce(func.sum(Payment.amount), 0.0))
    rev_type_q = db.query(Sale.sale_type, func.coalesce(func.sum(Sale.net_amount), 0.0))
    exp_cat_q = db.query(Expense.category, func.coalesce(func.sum(Expense.amount), 0.0))

    if start_date:
        sale_q = sale_q.filter(Sale.sale_date >= start_date)
        exp_q = exp_q.filter(Expense.expense_date >= start_date)
        pay_q = pay_q.filter(Payment.payment_date >= start_date)
        rev_type_q = rev_type_q.filter(Sale.sale_date >= start_date)
        exp_cat_q = exp_cat_q.filter(Expense.expense_date >= start_date)
    if end_date:
        sale_q = sale_q.filter(Sale.sale_date <= end_date)
        exp_q = exp_q.filter(Expense.expense_date <= end_date)
        pay_q = pay_q.filter(Payment.payment_date <= end_date)
        rev_type_q = rev_type_q.filter(Sale.sale_date <= end_date)
        exp_cat_q = exp_cat_q.filter(Expense.expense_date <= end_date)

    revenue = round(float(sale_q.scalar() or 0.0), 2)
    expenses = round(float(exp_q.scalar() or 0.0), 2)
    cash_collected = round(float(pay_q.scalar() or 0.0), 2)
    profit = round(revenue - expenses, 2)

    all_sales_net = float(db.query(func.coalesce(func.sum(Sale.net_amount), 0.0)).scalar() or 0.0)
    all_paid = float(db.query(func.coalesce(func.sum(Payment.amount), 0.0)).scalar() or 0.0)
    receivables = round(max(0.0, all_sales_net - all_paid), 2)

    rev_by_type = [
        {"sale_type": r[0], "amount": round(float(r[1] or 0.0), 2)}
        for r in rev_type_q.group_by(Sale.sale_type).all()
    ]
    exp_by_cat = [
        {"category": r[0], "amount": round(float(r[1] or 0.0), 2)}
        for r in exp_cat_q.group_by(Expense.category).all()
    ]

    return {
        "start_date": start_date,
        "end_date": end_date,
        "currency": settings.currency,
        "recognized_revenue": revenue,
        "recorded_expenses": expenses,
        "operating_profit": profit,
        "cash_collected": cash_collected,
        "accounts_receivable": receivables,
        "revenue_by_type": rev_by_type,
        "expense_by_category": exp_by_cat,
    }
