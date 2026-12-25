from __future__ import annotations

from datetime import date, timedelta

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.core import AlertAcknowledgement
from app.models.inventory_care import FeedProduct, MortalityEvent, VaccinationSchedule
from app.models.livestock import Flock
from app.models.production import EggCollection, WeightRecord
from app.services.audit import get_farm_settings
from app.services.feed import get_feed_on_hand
from app.services.population import get_flock_balance


def compute_alerts(db: Session, as_of_date: date | None = None) -> list[dict]:
    """
    Computes actionable alerts from live database state using configurable FarmSettings thresholds:
    - low_feed
    - vaccine_due
    - unusual_mortality
    - poor_growth
    - egg_decline
    """
    ref = as_of_date or date.today()
    settings = get_farm_settings(db)
    acks = {a.alert_key: a for a in db.query(AlertAcknowledgement).all()}
    alerts: list[dict] = []

    def _add(
        alert_key: str,
        alert_type: str,
        severity: str,
        title: str,
        message: str,
        entity_type: str,
        entity_id: int | None = None,
        metric_value: float | None = None,
        threshold_value: float | None = None,
    ):
        ack = acks.get(alert_key)
        alerts.append(
            {
                "alert_key": alert_key,
                "alert_type": alert_type,
                "severity": severity,
                "title": title,
                "message": message,
                "entity_type": entity_type,
                "entity_id": entity_id,
                "metric_value": metric_value,
                "threshold_value": threshold_value,
                "acknowledged": ack is not None,
                "acknowledged_at": ack.acknowledged_at if ack else None,
            }
        )

    # 1. Low feed stock
    products = db.query(FeedProduct).filter(FeedProduct.is_active == True).all()  # noqa: E712
    for p in products:
        on_hand = get_feed_on_hand(db, p.id, ref)
        if on_hand <= p.reorder_threshold:
            sev = "critical" if on_hand <= max(0.0, p.reorder_threshold * 0.25) else "warning"
            _add(
                alert_key=f"low_feed:{p.id}:{int(on_hand)}",
                alert_type="low_feed",
                severity=sev,
                title=f"Low feed: {p.name}",
                message=(
                    f"Stock on hand is {on_hand:g} {p.unit}, at or below reorder threshold "
                    f"of {p.reorder_threshold:g} {p.unit}."
                ),
                entity_type="feed_product",
                entity_id=p.id,
                metric_value=round(on_hand, 2),
                threshold_value=p.reorder_threshold,
            )

    # 2. Vaccinations due or overdue
    horizon = ref + timedelta(days=settings.vaccine_alert_days)
    due_vax = (
        db.query(VaccinationSchedule, Flock.name)
        .join(Flock, Flock.id == VaccinationSchedule.flock_id)
        .filter(
            VaccinationSchedule.status == "scheduled",
            VaccinationSchedule.scheduled_date <= horizon,
        )
        .order_by(VaccinationSchedule.scheduled_date.asc())
        .all()
    )
    for v, flock_name in due_vax:
        days_left = (v.scheduled_date - ref).days
        if days_left < 0:
            sev = "critical"
            timing = f"overdue by {abs(days_left)} day(s)"
        elif days_left == 0:
            sev = "critical"
            timing = "due today"
        else:
            sev = "warning"
            timing = f"due in {days_left} day(s)"
        _add(
            alert_key=f"vaccine_due:{v.id}:{v.scheduled_date}",
            alert_type="vaccine_due",
            severity=sev,
            title=f"Vaccination {timing}: {v.vaccine_name}",
            message=f"Flock '{flock_name}' is scheduled for {v.vaccine_name} on {v.scheduled_date}.",
            entity_type="vaccination_schedule",
            entity_id=v.id,
            metric_value=float(days_left),
            threshold_value=float(settings.vaccine_alert_days),
        )

    # 3. Unusual mortality (last 7 days per active flock)
    week_start = ref - timedelta(days=6)
    active_flocks = db.query(Flock).filter(Flock.status == "active").all()
    for f in active_flocks:
        deaths_7d = int(
            db.query(func.coalesce(func.sum(MortalityEvent.quantity), 0))
            .filter(
                MortalityEvent.flock_id == f.id,
                MortalityEvent.event_date >= week_start,
                MortalityEvent.event_date <= ref,
            )
            .scalar()
            or 0
        )
        if deaths_7d <= 0:
            continue
        live_now = get_flock_balance(db, f.id, ref)
        base = live_now + deaths_7d
        pct = round((deaths_7d / base) * 100.0, 2) if base > 0 else 100.0
        if pct >= settings.mortality_alert_pct or deaths_7d >= settings.mortality_alert_count:
            sev = "critical" if pct >= settings.mortality_alert_pct * 2 or deaths_7d >= settings.mortality_alert_count * 2 else "warning"
            _add(
                alert_key=f"unusual_mortality:{f.id}:{ref}:{deaths_7d}",
                alert_type="unusual_mortality",
                severity=sev,
                title=f"Unusual mortality in {f.name}",
                message=(
                    f"{deaths_7d} deaths recorded in the last 7 days ({pct:.2f}% of flock). "
                    f"Threshold: {settings.mortality_alert_pct}% or {settings.mortality_alert_count} birds."
                ),
                entity_type="flock",
                entity_id=f.id,
                metric_value=pct,
                threshold_value=settings.mortality_alert_pct,
            )

    # 4. Poor growth (flock sample average declined vs previous measurement)
    for f in active_flocks:
        recent_samples = (
            db.query(WeightRecord)
            .filter(
                WeightRecord.flock_id == f.id,
                WeightRecord.record_type == "flock_sample",
                WeightRecord.recorded_date <= ref,
            )
            .order_by(WeightRecord.recorded_date.desc(), WeightRecord.id.desc())
            .limit(2)
            .all()
        )
        if len(recent_samples) == 2:
            latest, prev = recent_samples[0], recent_samples[1]
            if prev.weight_grams > 0:
                change_pct = ((latest.weight_grams - prev.weight_grams) / prev.weight_grams) * 100.0
                if change_pct <= -settings.poor_growth_decline_pct:
                    _add(
                        alert_key=f"poor_growth:{f.id}:{latest.id}",
                        alert_type="poor_growth",
                        severity="warning",
                        title=f"Weight decline in {f.name}",
                        message=(
                            f"Latest flock sample avg ({latest.weight_grams:.0f} g on {latest.recorded_date}) "
                            f"dropped {abs(change_pct):.1f}% from previous ({prev.weight_grams:.0f} g on {prev.recorded_date})."
                        ),
                        entity_type="flock",
                        entity_id=f.id,
                        metric_value=round(change_pct, 2),
                        threshold_value=-settings.poor_growth_decline_pct,
                    )

    # 5. Egg production decline (last 3 days daily avg vs previous 7 days daily avg)
    recent_start = ref - timedelta(days=2)
    prior_end = recent_start - timedelta(days=1)
    prior_start = prior_end - timedelta(days=6)
    for f in active_flocks:
        recent_total = int(
            db.query(func.coalesce(func.sum(EggCollection.total_qty), 0))
            .filter(
                EggCollection.flock_id == f.id,
                EggCollection.collection_date >= recent_start,
                EggCollection.collection_date <= ref,
            )
            .scalar()
            or 0
        )
        recent_days = int(
            db.query(func.count(func.distinct(EggCollection.collection_date)))
            .filter(
                EggCollection.flock_id == f.id,
                EggCollection.collection_date >= recent_start,
                EggCollection.collection_date <= ref,
            )
            .scalar()
            or 0
        )
        prior_total = int(
            db.query(func.coalesce(func.sum(EggCollection.total_qty), 0))
            .filter(
                EggCollection.flock_id == f.id,
                EggCollection.collection_date >= prior_start,
                EggCollection.collection_date <= prior_end,
            )
            .scalar()
            or 0
        )
        prior_days = int(
            db.query(func.count(func.distinct(EggCollection.collection_date)))
            .filter(
                EggCollection.flock_id == f.id,
                EggCollection.collection_date >= prior_start,
                EggCollection.collection_date <= prior_end,
            )
            .scalar()
            or 0
        )
        if recent_days >= 1 and prior_days >= 3 and prior_total > 0:
            recent_avg = recent_total / recent_days
            prior_avg = prior_total / prior_days
            drop_pct = ((prior_avg - recent_avg) / prior_avg) * 100.0
            if drop_pct >= settings.egg_decline_alert_pct:
                _add(
                    alert_key=f"egg_decline:{f.id}:{ref}",
                    alert_type="egg_decline",
                    severity="warning",
                    title=f"Egg production decline in {f.name}",
                    message=(
                        f"Recent avg ({recent_avg:.1f} eggs/day) is down {drop_pct:.1f}% "
                        f"vs prior 7-day avg ({prior_avg:.1f} eggs/day)."
                    ),
                    entity_type="flock",
                    entity_id=f.id,
                    metric_value=round(drop_pct, 2),
                    threshold_value=settings.egg_decline_alert_pct,
                )

    severity_rank = {"critical": 0, "warning": 1, "info": 2}
    alerts.sort(key=lambda a: (a["acknowledged"], severity_rank.get(a["severity"], 9), a["title"]))
    return alerts
