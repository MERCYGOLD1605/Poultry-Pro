from __future__ import annotations

from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.models.core import User
from app.schemas.reports import DashboardKPIs
from app.services.dashboard import get_dashboard_kpis

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("", response_model=DashboardKPIs)
def read_dashboard(
    as_of_date: Optional[date] = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    data = get_dashboard_kpis(db, as_of_date)
    # Hide financial profit figures from worker accounts if desired while keeping operational dashboard intact
    if user.role == "worker":
        data["revenue_this_month"] = 0.0
        data["expenses_this_month"] = 0.0
        data["profit_this_month"] = 0.0
        data["cash_collected_this_month"] = 0.0
        data["receivables_total"] = 0.0
        data["finance_trend"] = []
    return DashboardKPIs(**data)
