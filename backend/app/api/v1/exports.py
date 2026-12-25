from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.core.deps import get_current_user, get_db
from app.models.commercial import Customer, Expense, Payment, Sale
from app.models.core import AlertAcknowledgement, AuditLog, FarmSettings, User
from app.models.inventory_care import (
    FeedLedger,
    FeedProduct,
    HatcheryBatch,
    HealthEvent,
    MortalityEvent,
    VaccinationSchedule,
)
from app.models.livestock import (
    Bird,
    Breed,
    Flock,
    LayingStatusEvent,
    PopulationLedger,
    Shed,
)
from app.models.production import EggCollection, EggInventoryLedger, WeightRecord
from app.services.alerts import compute_alerts

router = APIRouter(prefix="/exports", tags=["Exports"])

ALL_MODELS = [
    FarmSettings,
    User,
    AuditLog,
    AlertAcknowledgement,
    Breed,
    Shed,
    Flock,
    Bird,
    PopulationLedger,
    LayingStatusEvent,
    EggCollection,
    EggInventoryLedger,
    WeightRecord,
    FeedProduct,
    FeedLedger,
    HealthEvent,
    VaccinationSchedule,
    MortalityEvent,
    HatcheryBatch,
    Customer,
    Sale,
    Payment,
    Expense,
]

DASHBOARD_MODELS = [
    Breed,
    Shed,
    Flock,
    Bird,
    PopulationLedger,
    LayingStatusEvent,
    EggCollection,
    EggInventoryLedger,
    WeightRecord,
    FeedProduct,
    FeedLedger,
    HealthEvent,
    VaccinationSchedule,
    MortalityEvent,
    HatcheryBatch,
    Customer,
    Sale,
    Payment,
]

EXPORT_MODELS: dict[str, list[type]] = {
    "dashboard": DASHBOARD_MODELS,
    "sheds": [Shed, Flock],
    "livestock": [Breed, Shed, Flock, Bird, PopulationLedger, LayingStatusEvent],
    "eggs": [EggCollection, EggInventoryLedger, Flock, Shed],
    "weights": [WeightRecord, Flock, Bird, Shed],
    "feed": [FeedProduct, FeedLedger, Flock, Shed],
    "health": [HealthEvent, VaccinationSchedule, MortalityEvent, Flock, Shed],
    "hatchery": [HatcheryBatch, Flock, Breed, Shed],
    "sales": [Customer, Sale, Payment, Flock, Shed],
    "finance": [Sale, Payment, Expense],
    "alerts": [AlertAcknowledgement],
    "reports": ALL_MODELS,
    "admin": [FarmSettings, User, AuditLog, AlertAcknowledgement],
}


def _spreadsheet_value(value):
    if isinstance(value, (datetime, date, time)):
        return value.isoformat()
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (dict, list, tuple)):
        return str(value)
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return f"'{value}"
    return value


def _write_model_sheet(workbook: Workbook, db: Session, model: type) -> None:
    sheet = workbook.create_sheet(title=model.__tablename__[:31])
    columns = [
        column
        for column in inspect(model).columns
        if not (model is User and column.name == "password_hash")
    ]
    sheet.append([column.name.replace("_", " ").title() for column in columns])

    primary_keys = inspect(model).primary_key
    query = db.query(model).order_by(*primary_keys)
    for record in query.yield_per(1000):
        sheet.append([_spreadsheet_value(getattr(record, column.name)) for column in columns])


@router.get("/{section}")
def export_section(
    section: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    models = EXPORT_MODELS.get(section)
    if models is None:
        raise HTTPException(status_code=404, detail="Export section not found.")
    if section in {"finance"} and user.role not in {"admin", "manager"}:
        raise HTTPException(status_code=403, detail="Finance exports require admin or manager access.")
    if section == "reports" and user.role not in {"admin", "manager"}:
        raise HTTPException(status_code=403, detail="Reports exports require admin or manager access.")
    if section == "admin" and user.role != "admin":
        raise HTTPException(status_code=403, detail="Administration exports require admin access.")

    workbook = Workbook(write_only=True)
    for model in models:
        _write_model_sheet(workbook, db, model)

    if section == "alerts":
        alerts_sheet = workbook.create_sheet(title="Current Alerts")
        alerts = compute_alerts(db)
        if alerts:
            alert_columns = list(alerts[0].keys())
            alerts_sheet.append([key.replace("_", " ").title() for key in alert_columns])
            for alert in alerts:
                alerts_sheet.append([_spreadsheet_value(alert.get(key)) for key in alert_columns])
        else:
            alerts_sheet.append(["No current alerts"])

    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    filename = f"poultrypro_{section}_{date.today().isoformat()}.xlsx"
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
