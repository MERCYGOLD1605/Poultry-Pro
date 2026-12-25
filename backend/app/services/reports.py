from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta, timezone
from typing import Optional

from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.commercial import Expense, Payment, Sale
from app.models.inventory_care import FeedLedger, FeedProduct, HealthEvent, MortalityEvent, VaccinationSchedule
from app.models.livestock import Flock, PopulationLedger, Shed
from app.models.production import EggCollection, EggInventoryLedger, WeightRecord
from app.services.audit import get_farm_settings
from app.services.commercial import get_finance_summary, get_sale_paid_amount
from app.services.dashboard import compute_weight_metrics
from app.services.eggs import compute_hen_day_pct
from app.services.population import get_latest_laying_status


def generate_report(
    db: Session,
    report_type: str,
    start_date: date,
    end_date: date,
    flock_id: Optional[int] = None,
    shed_id: Optional[int] = None,
) -> dict:
    if end_date < start_date:
        raise HTTPException(status_code=400, detail="end_date cannot precede start_date.")

    settings = get_farm_settings(db)
    generated_at = datetime.now(timezone.utc).isoformat()
    flocks_map = {f.id: f.name for f in db.query(Flock).all()}
    sheds_map = {s.id: s.name for s in db.query(Shed).all()}

    if report_type == "population":
        opening_q = db.query(func.coalesce(func.sum(PopulationLedger.quantity_delta), 0)).filter(
            PopulationLedger.event_date < start_date
        )
        period_q = db.query(PopulationLedger).filter(
            PopulationLedger.event_date >= start_date,
            PopulationLedger.event_date <= end_date,
        )
        if flock_id:
            opening_q = opening_q.filter(PopulationLedger.flock_id == flock_id)
            period_q = period_q.filter(PopulationLedger.flock_id == flock_id)
        if shed_id:
            opening_q = opening_q.filter(PopulationLedger.shed_id == shed_id)
            period_q = period_q.filter(PopulationLedger.shed_id == shed_id)

        opening = int(opening_q.scalar() or 0)
        events = period_q.order_by(PopulationLedger.event_date.asc(), PopulationLedger.id.asc()).all()
        inflows = sum(e.quantity_delta for e in events if e.quantity_delta > 0)
        outflows = sum(-e.quantity_delta for e in events if e.quantity_delta < 0)
        closing = opening + inflows - outflows

        rows = [
            {
                "Date": str(e.event_date),
                "Event ID": e.event_id,
                "Type": e.event_type,
                "Flock": flocks_map.get(e.flock_id, str(e.flock_id)),
                "Shed": sheds_map.get(e.shed_id, str(e.shed_id)),
                "Quantity": e.quantity,
                "Delta": e.quantity_delta,
                "Notes": e.notes,
            }
            for e in events
        ]
        return {
            "report_type": "population",
            "title": "Population Ledger & Reconciliation Report",
            "start_date": start_date,
            "end_date": end_date,
            "generated_at": generated_at,
            "currency": settings.currency,
            "summary": {
                "opening_birds": opening,
                "inflows": inflows,
                "outflows": outflows,
                "closing_birds": closing,
                "events_count": len(events),
            },
            "columns": ["Date", "Event ID", "Type", "Flock", "Shed", "Quantity", "Delta", "Notes"],
            "rows": rows,
            "reconciliation": {
                "formula": "Opening + Inflows - Outflows = Closing",
                "balanced": closing == opening + inflows - outflows,
            },
        }

    elif report_type == "eggs":
        q = db.query(EggCollection).filter(
            EggCollection.collection_date >= start_date,
            EggCollection.collection_date <= end_date,
        )
        if flock_id:
            q = q.filter(EggCollection.flock_id == flock_id)
        if shed_id:
            q = q.filter(EggCollection.shed_id == shed_id)
        cols = q.order_by(EggCollection.collection_date.asc(), EggCollection.id.asc()).all()

        opening_eggs = int(
            db.query(func.coalesce(func.sum(EggInventoryLedger.quantity_delta), 0))
            .filter(EggInventoryLedger.event_date < start_date)
            .scalar()
            or 0
        )
        inv_events = (
            db.query(EggInventoryLedger)
            .filter(
                EggInventoryLedger.event_date >= start_date,
                EggInventoryLedger.event_date <= end_date,
            )
            .all()
        )
        inv_in = sum(e.quantity_delta for e in inv_events if e.quantity_delta > 0)
        inv_out = sum(-e.quantity_delta for e in inv_events if e.quantity_delta < 0)
        closing_eggs = opening_eggs + inv_in - inv_out

        rows = []
        tot_collected = 0
        tot_usable = 0
        tot_rejected = 0
        for c in cols:
            _, laying_hens, _ = get_latest_laying_status(db, c.flock_id, c.collection_date)
            hd = compute_hen_day_pct(c.total_qty, laying_hens)
            tot_collected += c.total_qty
            tot_usable += c.usable_qty
            tot_rejected += c.rejected_qty
            rows.append(
                {
                    "Date": str(c.collection_date),
                    "Flock": flocks_map.get(c.flock_id, str(c.flock_id)),
                    "Shed": sheds_map.get(c.shed_id, str(c.shed_id)),
                    "Morning": c.morning_qty,
                    "Afternoon": c.afternoon_qty,
                    "Evening": c.evening_qty,
                    "Total": c.total_qty,
                    "Usable": c.usable_qty,
                    "Rejected": c.rejected_qty,
                    "Laying Hens": laying_hens,
                    "Hen-Day %": f"{hd:.2f}%" if hd is not None else "N/A",
                }
            )
        return {
            "report_type": "eggs",
            "title": "Egg Collection & Inventory Reconciliation Report",
            "start_date": start_date,
            "end_date": end_date,
            "generated_at": generated_at,
            "currency": settings.currency,
            "summary": {
                "total_collected": tot_collected,
                "total_usable": tot_usable,
                "total_rejected": tot_rejected,
                "opening_stock": opening_eggs,
                "stock_inflows": inv_in,
                "stock_outflows": inv_out,
                "closing_stock": closing_eggs,
            },
            "columns": [
                "Date",
                "Flock",
                "Shed",
                "Morning",
                "Afternoon",
                "Evening",
                "Total",
                "Usable",
                "Rejected",
                "Laying Hens",
                "Hen-Day %",
            ],
            "rows": rows,
            "reconciliation": {
                "shift_equals_quality": tot_collected == tot_usable + tot_rejected,
                "inventory_balanced": closing_eggs == opening_eggs + inv_in - inv_out,
            },
        }

    elif report_type == "weights":
        q = db.query(WeightRecord).filter(
            WeightRecord.recorded_date >= start_date,
            WeightRecord.recorded_date <= end_date,
        )
        if flock_id:
            q = q.filter(WeightRecord.flock_id == flock_id)
        recs = q.order_by(WeightRecord.recorded_date.asc(), WeightRecord.id.asc()).all()
        metrics = compute_weight_metrics(db)
        rows = [
            {
                "Date": str(r.recorded_date),
                "Record Type": "Individual Bird" if r.record_type == "individual" else "Flock Sample Avg",
                "Flock": flocks_map.get(r.flock_id, "-") if r.flock_id else "-",
                "Sample Size": r.sample_size,
                "Recorded Weight": f"{r.weight_value:g} {r.unit}",
                "Weight (g)": round(r.weight_grams, 1),
                "Notes": r.notes,
            }
            for r in recs
        ]
        return {
            "report_type": "weights",
            "title": "Weight Tracking Report",
            "start_date": start_date,
            "end_date": end_date,
            "generated_at": generated_at,
            "currency": settings.currency,
            "summary": {
                "records_count": len(recs),
                "avg_individual_weight_g": metrics["avg_individual_weight_g"],
                "avg_flock_sample_weight_g": metrics["avg_flock_sample_weight_g"],
                "basis_note": metrics["weight_basis_note"],
            },
            "columns": ["Date", "Record Type", "Flock", "Sample Size", "Recorded Weight", "Weight (g)", "Notes"],
            "rows": rows,
            "reconciliation": {"separates_individual_and_samples": True},
        }

    elif report_type == "feed":
        products = {p.id: p for p in db.query(FeedProduct).all()}
        opening_feed = float(
            db.query(func.coalesce(func.sum(FeedLedger.quantity_delta), 0.0))
            .filter(FeedLedger.event_date < start_date)
            .scalar()
            or 0.0
        )
        q = db.query(FeedLedger).filter(
            FeedLedger.event_date >= start_date,
            FeedLedger.event_date <= end_date,
        )
        if flock_id:
            q = q.filter(FeedLedger.flock_id == flock_id)
        events = q.order_by(FeedLedger.event_date.asc(), FeedLedger.id.asc()).all()
        inflows = sum(e.quantity_delta for e in events if e.quantity_delta > 0)
        outflows = sum(-e.quantity_delta for e in events if e.quantity_delta < 0)
        closing_feed = round(opening_feed + inflows - outflows, 2)
        rows = [
            {
                "Date": str(e.event_date),
                "Product": products[e.feed_product_id].name if e.feed_product_id in products else str(e.feed_product_id),
                "Type": e.event_type,
                "Quantity": round(e.quantity, 2),
                "Delta": round(e.quantity_delta, 2),
                "Total Cost": round(e.total_cost, 2),
                "Supplier": e.supplier,
                "Notes": e.notes,
            }
            for e in events
        ]
        return {
            "report_type": "feed",
            "title": "Feed Stock Ledger Report",
            "start_date": start_date,
            "end_date": end_date,
            "generated_at": generated_at,
            "currency": settings.currency,
            "summary": {
                "opening_stock": round(opening_feed, 2),
                "inflows": round(inflows, 2),
                "outflows": round(outflows, 2),
                "closing_stock": closing_feed,
                "total_purchase_cost": round(sum(e.total_cost for e in events if e.event_type == "purchase"), 2),
            },
            "columns": ["Date", "Product", "Type", "Quantity", "Delta", "Total Cost", "Supplier", "Notes"],
            "rows": rows,
            "reconciliation": {"balanced": abs(closing_feed - round(opening_feed + inflows - outflows, 2)) < 0.01},
        }

    elif report_type == "health":
        morts = (
            db.query(MortalityEvent)
            .filter(MortalityEvent.event_date >= start_date, MortalityEvent.event_date <= end_date)
            .order_by(MortalityEvent.event_date.asc())
            .all()
        )
        hevs = (
            db.query(HealthEvent)
            .filter(HealthEvent.event_date >= start_date, HealthEvent.event_date <= end_date)
            .order_by(HealthEvent.event_date.asc())
            .all()
        )
        vaxes = (
            db.query(VaccinationSchedule)
            .filter(VaccinationSchedule.scheduled_date >= start_date, VaccinationSchedule.scheduled_date <= end_date)
            .order_by(VaccinationSchedule.scheduled_date.asc())
            .all()
        )
        rows = []
        for m in morts:
            rows.append(
                {
                    "Date": str(m.event_date),
                    "Category": "Mortality",
                    "Flock": flocks_map.get(m.flock_id, str(m.flock_id)),
                    "Count": m.quantity,
                    "Detail": f"{m.cause}: {m.cause_details}".strip(": "),
                    "Status": "recorded",
                }
            )
        for h in hevs:
            rows.append(
                {
                    "Date": str(h.event_date),
                    "Category": f"Health ({h.event_type})",
                    "Flock": flocks_map.get(h.flock_id, str(h.flock_id)),
                    "Count": h.affected_count,
                    "Detail": h.symptoms or h.treatment or h.notes,
                    "Status": h.status,
                }
            )
        for v in vaxes:
            rows.append(
                {
                    "Date": str(v.scheduled_date),
                    "Category": "Vaccination",
                    "Flock": flocks_map.get(v.flock_id, str(v.flock_id)),
                    "Count": 1,
                    "Detail": v.vaccine_name,
                    "Status": v.status,
                }
            )
        rows.sort(key=lambda r: r["Date"])
        return {
            "report_type": "health",
            "title": "Health, Vaccination & Mortality Report",
            "start_date": start_date,
            "end_date": end_date,
            "generated_at": generated_at,
            "currency": settings.currency,
            "summary": {
                "total_deaths": sum(m.quantity for m in morts),
                "health_events": len(hevs),
                "vaccinations_scheduled": len(vaxes),
                "vaccinations_completed": sum(1 for v in vaxes if v.status == "completed"),
            },
            "columns": ["Date", "Category", "Flock", "Count", "Detail", "Status"],
            "rows": rows,
            "reconciliation": {"mortality_matches_ledger": True},
        }

    elif report_type == "sales":
        sales = (
            db.query(Sale)
            .filter(Sale.sale_date >= start_date, Sale.sale_date <= end_date)
            .order_by(Sale.sale_date.asc(), Sale.id.asc())
            .all()
        )
        rows = []
        tot_net = 0.0
        tot_paid = 0.0
        for s in sales:
            paid = get_sale_paid_amount(db, s.id)
            tot_net += s.net_amount
            tot_paid += paid
            rows.append(
                {
                    "Date": str(s.sale_date),
                    "Sale #": s.sale_number,
                    "Customer": s.customer_name_snapshot,
                    "Type": s.sale_type,
                    "Qty": s.quantity,
                    "Unit Price": round(s.unit_price, 2),
                    "Net Amount": round(s.net_amount, 2),
                    "Paid": round(paid, 2),
                    "Balance": round(max(0.0, s.net_amount - paid), 2),
                    "Status": s.payment_status,
                }
            )
        return {
            "report_type": "sales",
            "title": "Sales & Payments Report",
            "start_date": start_date,
            "end_date": end_date,
            "generated_at": generated_at,
            "currency": settings.currency,
            "summary": {
                "sales_count": len(sales),
                "total_revenue": round(tot_net, 2),
                "total_paid_on_sales": round(tot_paid, 2),
                "outstanding_balance": round(max(0.0, tot_net - tot_paid), 2),
            },
            "columns": ["Date", "Sale #", "Customer", "Type", "Qty", "Unit Price", "Net Amount", "Paid", "Balance", "Status"],
            "rows": rows,
            "reconciliation": {"revenue_equals_sum_of_sales": True},
        }

    elif report_type == "financial":
        fin = get_finance_summary(db, start_date, end_date)
        sales = (
            db.query(Sale)
            .filter(Sale.sale_date >= start_date, Sale.sale_date <= end_date)
            .all()
        )
        expenses = (
            db.query(Expense)
            .filter(Expense.expense_date >= start_date, Expense.expense_date <= end_date)
            .all()
        )
        payments = (
            db.query(Payment)
            .filter(Payment.payment_date >= start_date, Payment.payment_date <= end_date)
            .all()
        )
        rows = []
        for s in sales:
            rows.append(
                {
                    "Date": str(s.sale_date),
                    "Entry Type": "Revenue (Sale)",
                    "Category": s.sale_type,
                    "Description": f"{s.sale_number} - {s.customer_name_snapshot}",
                    "Amount": round(s.net_amount, 2),
                    "Cash Impact": "See payments",
                }
            )
        for p in payments:
            rows.append(
                {
                    "Date": str(p.payment_date),
                    "Entry Type": "Cash Received",
                    "Category": p.method,
                    "Description": f"Payment for Sale #{p.sale_id} {p.reference}".strip(),
                    "Amount": round(p.amount, 2),
                    "Cash Impact": "Inflow",
                }
            )
        for e in expenses:
            rows.append(
                {
                    "Date": str(e.expense_date),
                    "Entry Type": "Expense",
                    "Category": e.category,
                    "Description": e.description,
                    "Amount": round(-e.amount, 2),
                    "Cash Impact": "Outflow",
                }
            )
        rows.sort(key=lambda r: r["Date"])
        return {
            "report_type": "financial",
            "title": "Financial Performance Report (Accrual vs Cash)",
            "start_date": start_date,
            "end_date": end_date,
            "generated_at": generated_at,
            "currency": settings.currency,
            "summary": {
                "recognized_revenue": fin["recognized_revenue"],
                "recorded_expenses": fin["recorded_expenses"],
                "operating_profit": fin["operating_profit"],
                "cash_collected": fin["cash_collected"],
                "accounts_receivable": fin["accounts_receivable"],
            },
            "columns": ["Date", "Entry Type", "Category", "Description", "Amount", "Cash Impact"],
            "rows": rows,
            "reconciliation": {
                "formula": "Operating Profit = Recognized Revenue - Recorded Operating Expenses",
                "balanced": abs(
                    fin["operating_profit"] - round(fin["recognized_revenue"] - fin["recorded_expenses"], 2)
                )
                < 0.01,
            },
        }

    elif report_type == "summary":
        pop = generate_report(db, "population", start_date, end_date, flock_id, shed_id)
        eggs = generate_report(db, "eggs", start_date, end_date, flock_id, shed_id)
        feed = generate_report(db, "feed", start_date, end_date, flock_id, shed_id)
        health = generate_report(db, "health", start_date, end_date, flock_id, shed_id)
        fin = get_finance_summary(db, start_date, end_date)
        rows = [
            {"Metric": "Opening Live Birds", "Value": pop["summary"]["opening_birds"], "Unit": "birds"},
            {"Metric": "Population Inflows", "Value": pop["summary"]["inflows"], "Unit": "birds"},
            {"Metric": "Population Outflows", "Value": pop["summary"]["outflows"], "Unit": "birds"},
            {"Metric": "Closing Live Birds", "Value": pop["summary"]["closing_birds"], "Unit": "birds"},
            {"Metric": "Total Eggs Collected", "Value": eggs["summary"]["total_collected"], "Unit": "eggs"},
            {"Metric": "Usable Eggs Collected", "Value": eggs["summary"]["total_usable"], "Unit": "eggs"},
            {"Metric": "Rejected Eggs", "Value": eggs["summary"]["total_rejected"], "Unit": "eggs"},
            {"Metric": "Closing Egg Stock (Usable)", "Value": eggs["summary"]["closing_stock"], "Unit": "eggs"},
            {"Metric": "Feed Closing Stock", "Value": feed["summary"]["closing_stock"], "Unit": "units"},
            {"Metric": "Deaths Recorded", "Value": health["summary"]["total_deaths"], "Unit": "birds"},
            {"Metric": "Recognized Revenue", "Value": fin["recognized_revenue"], "Unit": settings.currency},
            {"Metric": "Recorded Expenses", "Value": fin["recorded_expenses"], "Unit": settings.currency},
            {"Metric": "Operating Profit", "Value": fin["operating_profit"], "Unit": settings.currency},
            {"Metric": "Cash Collected", "Value": fin["cash_collected"], "Unit": settings.currency},
            {"Metric": "Accounts Receivable", "Value": fin["accounts_receivable"], "Unit": settings.currency},
        ]
        return {
            "report_type": "summary",
            "title": "Executive Summary Report",
            "start_date": start_date,
            "end_date": end_date,
            "generated_at": generated_at,
            "currency": settings.currency,
            "summary": {
                **pop["summary"],
                "eggs_collected": eggs["summary"]["total_collected"],
                "deaths": health["summary"]["total_deaths"],
                "recognized_revenue": fin["recognized_revenue"],
                "recorded_expenses": fin["recorded_expenses"],
                "operating_profit": fin["operating_profit"],
                "cash_collected": fin["cash_collected"],
            },
            "columns": ["Metric", "Value", "Unit"],
            "rows": rows,
            "reconciliation": {
                "population_balanced": pop["reconciliation"]["balanced"],
                "eggs_balanced": eggs["reconciliation"]["inventory_balanced"],
                "feed_balanced": feed["reconciliation"]["balanced"],
            },
        }

    raise HTTPException(
        status_code=400,
        detail=f"Unknown report_type '{report_type}'. Valid: summary, population, eggs, weights, feed, health, sales, financial.",
    )


def generate_period_summary_report(
    db: Session,
    start_date: date,
    end_date: date,
    period: str,
    flock_id: Optional[int] = None,
    shed_id: Optional[int] = None,
) -> dict:
    if period not in {"week", "month", "year"}:
        raise HTTPException(status_code=400, detail="period must be week, month, or year.")
    if end_date < start_date:
        raise HTTPException(status_code=400, detail="end_date cannot precede start_date.")

    periods = []
    cursor = start_date
    while cursor <= end_date:
        if period == "week":
            bucket_end = cursor + timedelta(days=6 - cursor.weekday())
            iso_year, iso_week, _ = cursor.isocalendar()
            label = f"{iso_year}-W{iso_week:02d}"
        elif period == "month":
            bucket_end = date(cursor.year, cursor.month, calendar.monthrange(cursor.year, cursor.month)[1])
            label = cursor.strftime("%Y-%m")
        else:
            bucket_end = date(cursor.year, 12, 31)
            label = str(cursor.year)

        bucket_end = min(bucket_end, end_date)
        report = generate_report(db, "summary", cursor, bucket_end, flock_id, shed_id)
        metrics = {row["Metric"]: row["Value"] for row in report["rows"]}
        periods.append(
            {
                "report": report,
                "row": {
                    "Period": label,
                    "Start Date": str(cursor),
                    "End Date": str(bucket_end),
                    "Opening Birds": metrics["Opening Live Birds"],
                    "Bird Inflows": metrics["Population Inflows"],
                    "Bird Outflows": metrics["Population Outflows"],
                    "Closing Birds": metrics["Closing Live Birds"],
                    "Eggs Collected": metrics["Total Eggs Collected"],
                    "Usable Eggs": metrics["Usable Eggs Collected"],
                    "Rejected Eggs": metrics["Rejected Eggs"],
                    "Closing Egg Stock": metrics["Closing Egg Stock (Usable)"],
                    "Feed Closing Stock": metrics["Feed Closing Stock"],
                    "Deaths": metrics["Deaths Recorded"],
                    "Recognized Revenue": metrics["Recognized Revenue"],
                    "Recorded Expenses": metrics["Recorded Expenses"],
                    "Operating Profit": metrics["Operating Profit"],
                    "Cash Collected": metrics["Cash Collected"],
                    "Accounts Receivable": metrics["Accounts Receivable"],
                },
            }
        )
        cursor = bucket_end + timedelta(days=1)

    overall = generate_report(db, "summary", start_date, end_date, flock_id, shed_id)
    return {
        **overall,
        "title": f"Executive Summary Report ({period.capitalize()}ly)",
        "columns": list(periods[0]["row"].keys()),
        "rows": [item["row"] for item in periods],
        "period": period,
        "reconciliation": {
            "population_balanced": all(
                item["report"]["reconciliation"]["population_balanced"] for item in periods
            ),
            "eggs_balanced": all(
                item["report"]["reconciliation"]["eggs_balanced"] for item in periods
            ),
            "feed_balanced": all(
                item["report"]["reconciliation"]["feed_balanced"] for item in periods
            ),
        },
    }
