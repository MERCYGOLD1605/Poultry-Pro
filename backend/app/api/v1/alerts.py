from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.core.deps import get_client_ip, get_current_user, get_db, require_roles
from app.models.core import AlertAcknowledgement, User
from app.schemas.inventory_care import AlertAcknowledgeRequest, AlertItem
from app.services.alerts import compute_alerts
from app.services.audit import log_audit

router = APIRouter(prefix="/alerts", tags=["Alerts"])


@router.get("", response_model=list[AlertItem])
def list_alerts(
    include_acknowledged: bool = True,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    items = compute_alerts(db)
    if not include_acknowledged:
        items = [a for a in items if not a["acknowledged"]]
    return [AlertItem(**a) for a in items]


@router.post("/{alert_key}/acknowledge")
def acknowledge_alert(
    alert_key: str,
    payload: AlertAcknowledgeRequest,
    request: Request,
    user: User = Depends(require_roles("admin", "manager")),
    db: Session = Depends(get_db),
):
    existing = db.query(AlertAcknowledgement).filter(AlertAcknowledgement.alert_key == alert_key).first()
    if existing:
        return {"message": "Alert already acknowledged.", "alert_key": alert_key}
    ack = AlertAcknowledgement(
        alert_key=alert_key,
        acknowledged_by=user.id,
        note=payload.note,
    )
    db.add(ack)
    log_audit(db, "alert.acknowledge", "alert", alert_key, user, {"note": payload.note}, get_client_ip(request))
    db.commit()
    return {"message": "Alert acknowledged.", "alert_key": alert_key}
