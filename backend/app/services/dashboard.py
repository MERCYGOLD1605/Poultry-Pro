from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.commercial import Expense, Payment, Sale
from app.models.inventory_care import FeedProduct, HealthEvent, MortalityEvent
from app.models.livestock import Flock, Shed
from app.models.production import EggCollection, WeightRecord
from app.services.alerts import compute_alerts
from app.services.audit import get_farm_settings
from app.services.commercial import get_finance_summary
from app.services.eggs import compute_hen_day_pct, get_available_eggs
from app.services.feed import get_feed_on_hand
from app.services.population import (
    get_latest_laying_status,
    get_live_birds_total,
    get_population_by_age_class,
    get_shed_occupancy,
)


def compute_weight_metrics(db: Session) -> dict:
    """Strictly separates individual bird measurements and flock sample averages (BRD §6)."""
    ind_rows = db.query(WeightRecord).filter(WeightRecord.record_type == "individual").all()
    samp_rows = db.query(WeightRecord).filter(WeightRecord.record_type == "flock_sample").all()

    avg_ind = (
        round(sum(r.weight_grams for r in ind_rows) / len(ind_rows), 1)
        if ind_rows
        else None
    )
    total_samp_n = sum(r.sample_size for r in samp_rows)
    avg_samp = (
        round(sum(r.weight_grams * r.sample_size for r in samp_rows) / total_samp_n, 1)
        if total_samp_n > 0
        else None
    )

    total_n = len(ind_rows) + total_samp_n
    if total_n == 0:
        overall = None
        note = "No weight measurements recorded yet."
    elif ind_rows and samp_rows:
        overall = round(
            (sum(r.weight_grams for r in ind_rows) + sum(r.weight_grams * r.sample_size for r in samp_rows))
            / total_n,
            1,
        )
        note = f"Weighted across {len(ind_rows)} individual bird(s) and {len(samp_rows)} flock sample(s) (n={total_samp_n})."
    elif ind_rows:
        overall = avg_ind
        note = f"Based on {len(ind_rows)} individual bird measurement(s)."
    else:
        overall = avg_samp
        note = f"Based on {len(samp_rows)} flock sample average(s) (n={total_samp_n} birds sampled) — not individual bird records."

    return {
        "avg_recorded_weight_g": overall,
        "avg_individual_weight_g": avg_ind,
        "avg_flock_sample_weight_g": avg_samp,
        "weight_basis_note": note,
    }


def get_dashboard_kpis(db: Session, as_of_date: date | None = None) -> dict:
    ref = as_of_date or date.today()
    month_start = ref.replace(day=1)
    settings = get_farm_settings(db)

    live_birds = get_live_birds_total(db, ref)
    age_counts = get_population_by_age_class(db, ref)

    # Laying hens (strictly from LayingStatusEvent, never all adults!)
    flocks = db.query(Flock).all()
    eligible_hens_total = 0
    laying_hens_total = 0
    for f in flocks:
        el, la, _ = get_latest_laying_status(db, f.id, ref)
        eligible_hens_total += el
        laying_hens_total += la

    eggs_today_row = (
        db.query(
            func.coalesce(func.sum(EggCollection.total_qty), 0),
            func.coalesce(func.sum(EggCollection.usable_qty), 0),
        )
        .filter(EggCollection.collection_date == ref)
        .first()
    )
    eggs_today = int(eggs_today_row[0] or 0)
    eggs_usable_today = int(eggs_today_row[1] or 0)
    eggs_month = int(
        db.query(func.coalesce(func.sum(EggCollection.total_qty), 0))
        .filter(EggCollection.collection_date >= month_start, EggCollection.collection_date <= ref)
        .scalar()
        or 0
    )
    egg_stock_available = get_available_eggs(db, ref)
    hen_day_today = compute_hen_day_pct(eggs_today, laying_hens_total)

    weights = compute_weight_metrics(db)

    feed_products = db.query(FeedProduct).filter(FeedProduct.is_active == True).all()  # noqa: E712
    feed_balances = []
    feed_total = 0.0
    low_feed_count = 0
    for p in feed_products:
        bal = get_feed_on_hand(db, p.id, ref)
        feed_total += bal
        is_low = bal <= p.reorder_threshold
        if is_low:
            low_feed_count += 1
        feed_balances.append(
            {
                "id": p.id,
                "name": p.name,
                "unit": p.unit,
                "on_hand": bal,
                "reorder_threshold": p.reorder_threshold,
                "is_low": is_low,
            }
        )

    active_sick_row = (
        db.query(
            func.count(HealthEvent.id),
            func.coalesce(func.sum(HealthEvent.affected_count), 0),
        )
        .filter(HealthEvent.status == "active", HealthEvent.event_type.in_(["observation", "illness", "treatment"]))
        .first()
    )
    active_sickness_events = int(active_sick_row[0] or 0)
    active_affected_birds = int(active_sick_row[1] or 0)

    deaths_today = int(
        db.query(func.coalesce(func.sum(MortalityEvent.quantity), 0))
        .filter(MortalityEvent.event_date == ref)
        .scalar()
        or 0
    )
    deaths_month = int(
        db.query(func.coalesce(func.sum(MortalityEvent.quantity), 0))
        .filter(MortalityEvent.event_date >= month_start, MortalityEvent.event_date <= ref)
        .scalar()
        or 0
    )

    fin = get_finance_summary(db, start_date=month_start, end_date=ref)

    alerts = compute_alerts(db, ref)
    open_alerts = [a for a in alerts if not a["acknowledged"]]
    critical_alerts = [a for a in open_alerts if a["severity"] == "critical"]

    # 14-day egg production trend
    trend_start = ref - timedelta(days=13)
    egg_rows = {
        r[0]: (int(r[1] or 0), int(r[2] or 0))
        for r in db.query(
            EggCollection.collection_date,
            func.sum(EggCollection.total_qty),
            func.sum(EggCollection.usable_qty),
        )
        .filter(EggCollection.collection_date >= trend_start, EggCollection.collection_date <= ref)
        .group_by(EggCollection.collection_date)
        .all()
    }
    egg_trend = []
    for i in range(14):
        d = trend_start + timedelta(days=i)
        tot, use = egg_rows.get(d, (0, 0))
        egg_trend.append({"date": d.isoformat(), "total": tot, "usable": use})

    # 6-month financial trend
    finance_trend = []
    y, m = ref.year, ref.month
    months: list[tuple[int, int]] = []
    for _ in range(6):
        months.append((y, m))
        m -= 1
        if m == 0:
            m = 12
            y -= 1
    months.reverse()
    for yy, mm in months:
        ms = date(yy, mm, 1)
        if mm == 12:
            me = date(yy, 12, 31)
        else:
            me = date(yy, mm + 1, 1) - timedelta(days=1)
        s_rev = float(
            db.query(func.coalesce(func.sum(Sale.net_amount), 0.0))
            .filter(Sale.sale_date >= ms, Sale.sale_date <= me)
            .scalar()
            or 0.0
        )
        s_exp = float(
            db.query(func.coalesce(func.sum(Expense.amount), 0.0))
            .filter(Expense.expense_date >= ms, Expense.expense_date <= me)
            .scalar()
            or 0.0
        )
        s_cash = float(
            db.query(func.coalesce(func.sum(Payment.amount), 0.0))
            .filter(Payment.payment_date >= ms, Payment.payment_date <= me)
            .scalar()
            or 0.0
        )
        finance_trend.append(
            {
                "month": ms.strftime("%b %Y"),
                "revenue": round(s_rev, 2),
                "expenses": round(s_exp, 2),
                "profit": round(s_rev - s_exp, 2),
                "cash": round(s_cash, 2),
            }
        )

    sheds = db.query(Shed).filter(Shed.is_active == True).order_by(Shed.name.asc()).all()  # noqa: E712
    pop_by_shed = [
        {
            "shed_id": s.id,
            "name": s.name,
            "capacity": s.capacity,
            "occupancy": get_shed_occupancy(db, s.id, ref),
        }
        for s in sheds
    ]

    return {
        "as_of_date": ref,
        "currency": settings.currency,
        "live_birds": live_birds,
        "chicks": age_counts["chick"],
        "growers": age_counts["grower"],
        "adults": age_counts["adult"],
        "laying_hens": laying_hens_total,
        "eligible_hens": eligible_hens_total,
        "eggs_today": eggs_today,
        "eggs_usable_today": eggs_usable_today,
        "eggs_this_month": eggs_month,
        "egg_stock_available": egg_stock_available,
        "hen_day_production_pct_today": hen_day_today,
        **weights,
        "feed_stock_total": round(feed_total, 2),
        "low_feed_products": low_feed_count,
        "active_sickness_events": active_sickness_events,
        "active_affected_birds": active_affected_birds,
        "deaths_today": deaths_today,
        "deaths_this_month": deaths_month,
        "revenue_this_month": fin["recognized_revenue"],
        "expenses_this_month": fin["recorded_expenses"],
        "profit_this_month": fin["operating_profit"],
        "cash_collected_this_month": fin["cash_collected"],
        "receivables_total": fin["accounts_receivable"],
        "open_alerts_count": len(open_alerts),
        "critical_alerts_count": len(critical_alerts),
        "egg_trend": egg_trend,
        "finance_trend": finance_trend,
        "population_by_shed": pop_by_shed,
        "population_by_age_class": [
            {"age_class": "Chicks", "count": age_counts["chick"]},
            {"age_class": "Growers", "count": age_counts["grower"]},
            {"age_class": "Adults", "count": age_counts["adult"]},
        ],
        "feed_balances": feed_balances,
    }
