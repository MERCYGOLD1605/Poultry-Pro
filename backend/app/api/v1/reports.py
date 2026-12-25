from __future__ import annotations

from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy.orm import Session

from app.core.deps import get_db, require_roles
from app.models.core import User
from app.schemas.reports import ReportResponse
from app.services.exports import export_csv, export_pdf, export_xlsx
from app.services.reports import generate_period_summary_report, generate_report

router = APIRouter(prefix="/reports", tags=["Reports & Exports"])


def _default_dates(start_date: Optional[date], end_date: Optional[date]) -> tuple[date, date]:
    ed = end_date or date.today()
    sd = start_date or ed.replace(day=1)
    return sd, ed


@router.get("/{report_type}", response_model=ReportResponse)
def read_report(
    report_type: str,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    period: Optional[Literal["week", "month", "year"]] = None,
    flock_id: Optional[int] = None,
    shed_id: Optional[int] = None,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    sd, ed = _default_dates(start_date, end_date)
    if period and report_type != "summary":
        raise HTTPException(status_code=400, detail="period grouping is only available for summary reports.")
    data = (
        generate_period_summary_report(db, sd, ed, period, flock_id, shed_id)
        if period
        else generate_report(db, report_type, sd, ed, flock_id, shed_id)
    )
    return ReportResponse(**data)


@router.get("/{report_type}/export")
def export_report(
    report_type: str,
    format: Literal["csv", "xlsx", "pdf"] = Query(default="csv"),
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    period: Optional[Literal["week", "month", "year"]] = None,
    flock_id: Optional[int] = None,
    shed_id: Optional[int] = None,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    sd, ed = _default_dates(start_date, end_date)
    if period and report_type != "summary":
        raise HTTPException(status_code=400, detail="period grouping is only available for summary reports.")
    report = (
        generate_period_summary_report(db, sd, ed, period, flock_id, shed_id)
        if period
        else generate_report(db, report_type, sd, ed, flock_id, shed_id)
    )
    period_suffix = f"_{period}" if period else ""
    base_name = f"poultrypro_{report_type}{period_suffix}_{sd}_{ed}"

    if format == "csv":
        content = export_csv(report)
        return Response(
            content=content,
            media_type="text/csv; charset=utf-8",
            headers={"Content-Disposition": f'attachment; filename="{base_name}.csv"'},
        )
    elif format == "xlsx":
        content = export_xlsx(report)
        return Response(
            content=content,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{base_name}.xlsx"'},
        )
    elif format == "pdf":
        content = export_pdf(report)
        return Response(
            content=content,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{base_name}.pdf"'},
        )
    raise HTTPException(status_code=400, detail="Unsupported export format.")
